# Standalone Python service and React front end, no Laravel

The brief expects new modules around the existing Laravel 8 Dalila, but the organisers will not give us its code. We build from scratch: a Python HTTP service that implements the brief's `POST /carte/chatbot` contract exactly (message, history, lang, contexte in; message with `[[ZONE]]`, `[[LOT]]`, `[[CHOIX]]`, `[[PDF]]` tags, log_id, source, action out), over the provided MariaDB dump, and a React front end modelled on the new interactive map (banner, search panel, clustered map, floating Dalila), responsive for desktop and mobile.

The brief accepts a separate Python service with an HTTP API, and keeping its contract means the AFI could point its existing widget at our service. We rebuild only the "modules existants" the demo needs (land search, proximity, knowledge base), plus the zone cahier des charges rules from AFI's deck.
