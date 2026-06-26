# RUNBOOK — bring QueueStorm Investigator up from scratch

A stranger should be able to copy-paste this from a clean clone to a working `curl` test
with no missing steps. Pick **one** stack. The Node stack is the primary submission.

Prerequisites: Node 20+ **or** Python 3.11+, plus `git` and `curl`. No GPU. No secrets
required (the service runs fully on its rules engine with no LLM key).

---

## 0. Clone
```bash
git clone <REPO_URL> queuestorm-investigator
cd queuestorm-investigator
```

---

## A. Node (primary)

```bash
cd node-service
npm ci                      # installs express, ajv, dotenv (or: npm install)
npm test                    # optional: 34 tests should pass
PORT=8000 node src/server.js
```
The server logs `{"event":"server_started","port":8000,...}` and binds `0.0.0.0:8000`.

In another terminal:
```bash
curl -s http://localhost:8000/health
# -> {"status":"ok"}

curl -s -X POST http://localhost:8000/analyze-ticket \
  -H "Content-Type: application/json" \
  --data @../samples/sample_cases_input_TKT-001.json
# -> full JSON analysis (case_type: wrong_transfer, severity: high, ...)
```

Keep it running across a session with a process manager:
```bash
npm i -g pm2
pm2 start src/server.js --name queuestorm
pm2 logs queuestorm
```

---

## B. Python (fallback)

```bash
cd python-service
python -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -q                            # optional: 16 tests should pass
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Test from another terminal (same `curl` commands as section A).

Keep it alive on a bare VM:
```bash
nohup uvicorn app.main:app --host 0.0.0.0 --port 8000 > queuestorm.log 2>&1 &
```

---

## C. Docker (either stack)

```bash
# Node
docker build -t queuestorm-node ./node-service
docker run -p 8000:8000 queuestorm-node            # add --env-file judging.env if using an LLM key

# Python
docker build -t queuestorm-python ./python-service
docker run -p 8000:8000 queuestorm-python
```
Then run the `curl` checks from section A against `http://localhost:8000`.

---

## D. Optional: enable the LLM polish

Only if you want LLM-polished wording (not required for scoring):
```bash
# create judging.env (DO NOT commit it)
cat > judging.env <<'EOF'
PORT=8000
LLM_ENABLED=true
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...your-temporary-limited-quota-key...
MODEL_NAME=gpt-4o-mini
LLM_TIMEOUT_MS=8000
EOF

# Node
cd node-service && node -r dotenv/config src/server.js   # reads ../judging.env? use: env $(cat ../judging.env) ...
# or with Docker: docker run -p 8000:8000 --env-file judging.env queuestorm-node
```
If the key is missing or the call times out, the service silently falls back to the
deterministic reply — it never fails because of the LLM.

---

## E. Troubleshooting

| Symptom | Fix |
|---|---|
| `EADDRINUSE` / port busy | Change `PORT` (e.g. `PORT=8080 ...`) or stop the other process. |
| `npm ci` fails (no lockfile) | Run `npm install` instead. |
| `uvicorn: command not found` | Ensure the venv is activated, or run `python -m uvicorn app.main:app ...`. |
| `/health` not reachable from outside | Open the firewall / security-group port and confirm binding to `0.0.0.0`. |
| Bangla reply shows mojibake | Ensure the client sends/receives UTF-8; the API returns UTF-8 JSON. |

---

## F. Shut down cleanly
```bash
# pm2
pm2 delete queuestorm
# nohup background job
kill %1            # or: pkill -f "uvicorn app.main:app"
# docker
docker ps && docker stop <container_id>
```
