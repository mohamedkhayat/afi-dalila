"""QLoRA on Gemma 4 12B with Unsloth (ADR 0002), on mohamed-pc's 5090. Adapted from the team's gemma4-31b-unsloth notebook.

    python train.py train.jsonl val.jsonl out_dir [epochs=2] [max_steps=-1]

Text only (vision layers frozen), loss on the model's turns only. Tool calls and tool results are rendered by the model's own
chat template when it supports them; otherwise they are written as text in the same place, so the turn order is kept.
Prints its speed after 20 steps so the full run's time is known before it is spent.
"""
from __future__ import annotations

import json
import sys
import time

from unsloth import FastModel  # first: Unsloth patches transformers on import
from unsloth.chat_templates import get_chat_template, train_on_responses_only

import torch
from datasets import Dataset
from transformers import TrainerCallback
from trl import SFTConfig, SFTTrainer

MODEL = "unsloth/gemma-4-12b-it"
MAX_LEN = 4096


def as_text(msgs: list[dict]) -> list[dict]:
    """Tool calls and results as plain turns when the template cannot take them (Gemma's template has no `tool` role)."""
    out = []
    for m in msgs:
        role, content = m["role"], m.get("content") or ""
        if role == "assistant" and m.get("tool_calls"):
            calls = [{"name": c["function"]["name"], "arguments": json.loads(c["function"]["arguments"] or "{}")} for c in m["tool_calls"]]
            content = (content + "\n" if content else "") + "<tool_call>" + json.dumps(calls, ensure_ascii=False) + "</tool_call>"
        elif role == "tool":
            role, content = "user", "<tool_result>" + content + "</tool_result>"
        if out and out[-1]["role"] == role and role == "user":  # consecutive results: one turn
            out[-1]["content"] += "\n" + content
        else:
            out.append({"role": role, "content": content})
    return out


def render(tok, row: dict) -> str:
    msgs = row["messages"]
    if row.get("tools"):
        try:
            return tok.apply_chat_template(msgs, tools=row["tools"], tokenize=False).removeprefix("<bos>")
        except Exception:  # noqa: BLE001 - fall back to text turns
            pass
    return tok.apply_chat_template(as_text(msgs), tokenize=False).removeprefix("<bos>")


class Budget(TrainerCallback):
    """Stop cleanly after DALILA_TRAIN_MINUTES (the deadline matters more than the last steps); the LoRA is saved as usual."""

    def __init__(self):
        import os
        self.limit, self.t0 = float(os.environ.get("DALILA_TRAIN_MINUTES", "0")) * 60, time.time()

    def on_step_end(self, args, state, control, **kw):
        if self.limit and time.time() - self.t0 > self.limit:
            print(f"BUDGET reached at step {state.global_step}", flush=True)
            control.should_training_stop = True


class Speed(TrainerCallback):
    def __init__(self, total):
        self.total, self.t0 = total, None

    def on_step_begin(self, args, state, control, **kw):
        if state.global_step == 1:
            self.t0 = time.time()

    def on_step_end(self, args, state, control, **kw):
        if state.global_step == 21 and self.t0:
            per = (time.time() - self.t0) / 20
            print(f"SPEED {per:.2f} s/step, {self.total} steps ≈ {per * self.total / 60:.0f} min", flush=True)


def main() -> None:
    train_p, val_p, out = sys.argv[1], sys.argv[2], sys.argv[3]
    epochs = float(sys.argv[4]) if len(sys.argv) > 4 else 2
    max_steps = int(sys.argv[5]) if len(sys.argv) > 5 else -1
    model, tok = FastModel.from_pretrained(MODEL, max_seq_length=MAX_LEN, load_in_4bit=True, full_finetuning=False)
    model = FastModel.get_peft_model(model, finetune_vision_layers=False, finetune_language_layers=True, finetune_attention_modules=True,
                                     finetune_mlp_modules=True, r=16, lora_alpha=16, lora_dropout=0, bias="none", random_state=3407,
                                     use_gradient_checkpointing="unsloth")
    tok = get_chat_template(tok, chat_template="gemma-4")

    def load(p):
        rows = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
        texts = [render(tok, r) for r in rows]
        return Dataset.from_dict({"text": [t for t in texts if len(t) < MAX_LEN * 4]})

    train, val = load(train_p), load(val_p)
    bs, ga = 4, 4
    total = max_steps if max_steps > 0 else int(len(train) * epochs / (bs * ga))
    print(f"{len(train)} train, {len(val)} val, {total} steps", flush=True)
    trainer = SFTTrainer(model=model, tokenizer=tok, train_dataset=train, eval_dataset=val, callbacks=[Speed(total), Budget()],
                         args=SFTConfig(dataset_text_field="text", per_device_train_batch_size=bs, gradient_accumulation_steps=ga,
                                        warmup_steps=10, num_train_epochs=epochs, max_steps=max_steps, learning_rate=1e-4,
                                        logging_steps=10, eval_strategy="steps", eval_steps=100, save_steps=200, optim="adamw_8bit",
                                        weight_decay=0.001, lr_scheduler_type="cosine", seed=3407, report_to="none", output_dir=out,
                                        max_length=MAX_LEN, packing=False))
    trainer = train_on_responses_only(trainer, instruction_part="<|turn>user\n", response_part="<|turn>model\n")
    # Gemma 4 puts tool results inside the model's turn: never learn to write them (that would be inventing figures)
    text_tok = getattr(tok, "tokenizer", tok)  # the 12B loads a processor (text and images); ids live on its tokenizer
    start, end = text_tok.convert_tokens_to_ids("<|tool_response>"), text_tok.convert_tokens_to_ids("<tool_response|>")
    assert isinstance(start, int) and isinstance(end, int) and start != end, (start, end)

    def mask_tool_results(ex):
        labels, inside = list(ex["labels"]), False
        for i, t in enumerate(ex["input_ids"]):
            if t == start:
                inside = True
            if inside:
                labels[i] = -100
            if t == end:
                inside = False
        return {"labels": labels}

    trainer.train_dataset = trainer.train_dataset.map(mask_tool_results)
    if trainer.eval_dataset is not None:
        trainer.eval_dataset = trainer.eval_dataset.map(mask_tool_results)
    stats = trainer.train()
    print("TRAINED", stats.metrics, f"peak {torch.cuda.max_memory_reserved() / 2**30:.1f} GB", flush=True)
    model.save_pretrained(f"{out}/lora")
    tok.save_pretrained(f"{out}/lora")
    # one single file per quantisation: the LoRA merged into the 12B, converted by llama.cpp, then quantised
    for q in ("q8_0", "q4_k_m"):
        model.save_pretrained_gguf(f"{out}/gguf-{q}", tok, quantization_method=q)
        print("GGUF", q, flush=True)
    print("SAVED", out, flush=True)


if __name__ == "__main__":
    main()
