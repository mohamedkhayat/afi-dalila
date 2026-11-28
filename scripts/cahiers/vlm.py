"""Vision call to the llama-swap endpoint. Key and URL come from the environment, never from a file in the repo."""
import base64, json, os, time, urllib.request

BASE_URL = os.environ.get("AFI_LLM_BASE_URL", "http://100.80.43.34:8080/v1")
MODEL = os.environ.get("AFI_LLM_OCR_MAIN", "gemma4-31b-no-think")


def ask(images, prompt, max_tokens=4000, timeout=600):
    content = [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(open(p, "rb").read()).decode()}} for p in images]
    content.append({"type": "text", "text": prompt})
    body = json.dumps({"model": MODEL, "messages": [{"role": "user", "content": content}], "temperature": 0, "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(BASE_URL + "/chat/completions", body, {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["AFI_LLM_API_KEY"]})
    t = time.time()
    r = json.load(urllib.request.urlopen(req, timeout=timeout))
    return r["choices"][0]["message"]["content"], time.time() - t
