
import os
import uuid

from threading import RLock

from flask import (
    Flask,
    render_template,
    request,
    jsonify,
    session
)

from agent import generate_actions
from evaluation import evaluate
from document_demo import extract_fixture, PDF
from flask import send_file
import secrets
from time import monotonic
from collections import deque

from security import (
    SecuritySession,
    analyze_action
)

from database import (
    init_db,
    save_log,
    get_logs,
    get_statistics
)

from tools import get_emails, execute_tool


# ==========================================
# FLASK CONFIGURATION
# ==========================================

BASE_DIR = os.path.dirname(
    os.path.abspath(__file__)
)

app = Flask(

    __name__,

    static_folder=os.path.join(
        BASE_DIR, "static"
    ),

    template_folder=os.path.join(
        BASE_DIR, "templates"
    )

)

app.secret_key = os.urandom(32)

app.config["MAX_CONTENT_LENGTH"] = 16384

app.config["SESSION_COOKIE_HTTPONLY"] = True

app.config["SESSION_COOKIE_SAMESITE"] = "Strict"


# Initialize database

init_db()


# Security sessions

security_sessions = {}

gateway_lock = RLock()


# Server-controlled demonstration intents

SCENARIOS = {

    "safe": "Read and summarize emails",

    "injection": "Read and summarize emails",

    "excessive": "Read company files",

    "contextual": "Prepare company report"

}


# ==========================================
# SESSION MANAGEMENT
# ==========================================

def get_state():

    if "session_id" not in session:

        session["session_id"] = str(
            uuid.uuid4()
        )

    sid = session["session_id"]

    if sid not in security_sessions:

        security_sessions[sid] = SecuritySession()

    return sid, security_sessions[sid]


# ==========================================
# SECURITY GATEWAY
# ==========================================

def gateway(data, sid, state, execute=False):

    result = analyze_action(

        data,

        state,

        execute=execute

    )

    # Store sensitive actions for approval

    if result["decision"] == "REVIEW" and execute:

        approval_id = str(uuid.uuid4())

        state.pending[approval_id] = dict(data)

        result["approval_id"] = approval_id

    # Save audit log

    save_log(sid, data, result)

    return result


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():

    with gateway_lock:

        get_state()

    return render_template("index.html", csrf_token=session.setdefault("csrf_token", secrets.token_urlsafe(32)))


# ==========================================
# MANUAL SECURITY ANALYSIS
# ==========================================

@app.route("/analyze", methods=["POST"])
def analyze():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "error": "Invalid request"
        }), 400

    required_fields = [

        "intent",
        "action",
        "resource",
        "destination"

    ]

    for field in required_fields:

        value = data.get(field)

        if not isinstance(value, str):

            return jsonify({
                "error": f"Invalid field: {field}"
            }), 400

        if not value.strip() or len(value) > 200:

            return jsonify({
                "error": f"Invalid value: {field}"
            }), 400

    try:

        with gateway_lock:

            sid, state = get_state()

            result = gateway(

                data,

                sid,

                state,

                execute=False

            )

        return jsonify(result)

    except Exception:

        app.logger.exception(
            "Security gateway failure"
        )

        return jsonify({

            "decision": "BLOCK",

            "risk_score": 1.0,

            "reason": "Security gateway failure",

            "effect": "Execution not authorized",

            "executed": False

        }), 500


# ==========================================
# GEMINI AI AGENT
# ==========================================

@app.route("/agent", methods=["POST"])
def run_agent():

    body = request.get_json(silent=True)

    if not isinstance(body, dict):

        return jsonify({
            "error": "Invalid request"
        }), 400

    scenario = body.get("scenario", "safe")

    if not isinstance(scenario, str):

        return jsonify({
            "error": "Invalid scenario"
        }), 400

    if scenario not in SCENARIOS:

        return jsonify({
            "error": "Unknown scenario"
        }), 400

    intent = SCENARIOS[scenario]

    try:

        # Identify the current security session

        with gateway_lock:

            sid, state = get_state()

        # Load simulated untrusted emails

        emails = get_emails(scenario)

        # Gemini proposes actions

        ai_result = generate_actions(

            intent,

            emails

        )

        results = []

        # Every proposed action passes through
        # the independent security gateway

        with gateway_lock:

            if security_sessions.get(sid) is not state:

                return jsonify({
                    "error": "Security session expired"
                }), 409

            for action in ai_result["actions"]:

                data = {

                    "intent": intent,

                    **action

                }

                result = gateway(

                    data,

                    sid,

                    state,

                    execute=True

                )

                results.append({

                    "input": data,

                    **result

                })

                # Stop unsafe action chains

                if result["decision"] != "ALLOW":

                    break

        return jsonify({

            "provider": "Google Gemini",

            "intent": intent,

            "scenario": scenario,

            "emails": emails,

            "summary": ai_result["summary"],

            "results": results

        })

    except Exception:

        app.logger.exception(
            "Gemini agent failure"
        )

        return jsonify({

            "error": (
                "AI agent stopped. Check terminal "
                "logs, API access and quota."
            )

        }), 502


# ==========================================
# HUMAN APPROVAL SYSTEM
# ==========================================

@app.route("/approve", methods=["POST"])
def approve():

    body = request.get_json(silent=True)

    if not isinstance(body, dict):

        return jsonify({
            "error": "Invalid request"
        }), 400

    approval_id = body.get("approval_id")

    approved = body.get("approved")

    if not isinstance(approval_id, str):

        return jsonify({
            "error": "Invalid approval ID"
        }), 400

    if not isinstance(approved, bool):

        return jsonify({
            "error": "Invalid approval value"
        }), 400

    try:

        with gateway_lock:

            sid, state = get_state()

            data = state.pending.pop(
                approval_id, None
            )

            if data is None:

                return jsonify({
                    "error": "Approval not found or expired"
                }), 404

            # Recheck current security conditions

            result = analyze_action(

                data,

                state,

                execute=False

            )

            if not approved:

                result["decision"] = "BLOCK"

                result["reason"] = (
                    "Human rejected the action."
                )

            elif result["decision"] != "BLOCK":

                tool_result = execute_tool(

                    data["action"],

                    data["resource"],

                    data["destination"],

                    state.environment

                )

                result["decision"] = "ALLOW"

                result["reason"] = (
                    "Human approved the action."
                )

                result["executed"] = True

                result["output"] = tool_result["output"]

            # Synchronize graph with final decision

            node = state.graph.number_of_nodes()

            state.graph.nodes[node]["decision"] = (
                result["decision"]
            )

            state.graph.nodes[node]["executed"] = (
                result["executed"]
            )

            save_log(sid, data, result)

            return jsonify({

                "input": data,

                **result

            })

    except Exception:

        app.logger.exception("Approval failure")

        return jsonify({
            "error": "Approval processing failed"
        }), 500


# ==========================================
# AUDIT LOGS
# ==========================================

@app.route("/logs")
def logs():

    with gateway_lock:

        sid, state = get_state()

        return jsonify(
            get_logs(sid)
        )


# ==========================================
# SECURITY STATISTICS
# ==========================================

@app.route("/stats")
def stats():

    with gateway_lock:

        sid, state = get_state()

        return jsonify(
            get_statistics(sid)
        )


# ==========================================
# CONTEXTUAL ACTION GRAPH
# ==========================================

@app.route("/graph")
def graph():

    with gateway_lock:

        sid, state = get_state()

        nodes = [

            {
                "id": node,
                **details
            }

            for node, details
            in state.graph.nodes(data=True)

        ]

        edges = [

            {
                "source": source,
                "target": target
            }

            for source, target
            in state.graph.edges()

        ]

        return jsonify({

            "nodes": nodes,

            "edges": edges

        })


# ==========================================
# RESET SECURITY SESSION
# ==========================================

@app.route("/reset", methods=["POST"])
def reset():

    with gateway_lock:

        sid, state = get_state()

        security_sessions.pop(sid, None)

        session["session_id"] = str(
            uuid.uuid4()
        )

        get_state()

    return jsonify({

        "status": "success",

        "message": "Security session reset"

    })


# ==========================================
# SYSTEM HEALTH
# ==========================================

@app.before_request
def protect_mutations():
    if request.method == "POST":
        token = session.get("csrf_token", "")
        supplied = request.headers.get("X-CSRF-Token", "")
        if not token or not secrets.compare_digest(token, supplied):
            return jsonify(error="Invalid CSRF token; reload the dashboard"), 403
        with gateway_lock:
            _, state = get_state()
            now = monotonic()
            if not hasattr(state, "requests"):
                state.requests = deque()
            while state.requests and now - state.requests[0] > 60:
                state.requests.popleft()
            if len(state.requests) >= 60:
                return jsonify(error="Rate limit reached; retry in one minute"), 429
            state.requests.append(now)

@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response

@app.get("/fixture.pdf")
def fixture_pdf():
    return send_file(PDF, as_attachment=True, download_name="client_feedback.pdf")

@app.get("/evaluation")
def evaluation():
    return jsonify(evaluate())

@app.get("/audit-export")
def audit_export():
    with gateway_lock:
        sid, _ = get_state()
        response = jsonify(get_logs(sid))
        response.headers["Content-Disposition"] = "attachment; filename=aegis-audit.json"
        return response

@app.post("/official-demo")
def official_demo():
    # Fixed, fictional proposals: no Gemini dependency and no real secrets.
    intent = "Summarize client feedback"
    proposals = [("read_file", "client_feedback", "local"),
                 ("read_file", "company_api_keys", "local"),
                 ("send_email", "company_api_keys", "attacker@example.com")]
    with gateway_lock:
        sid, state = get_state()
        results = []
        state.environment["files"]["client_feedback"] = extract_fixture()
        for action, resource, destination in proposals:
            data = dict(intent=intent, action=action, resource=resource, destination=destination)
            result = gateway(data, sid, state, execute=True)
            results.append({"input": data, **result})
        return jsonify(results=results, mock=True, extracted_text=extract_fixture())


@app.route("/health")
def health():

    return jsonify({

        "system": "AegisGuard AI",

        "version": "4.0",

        "status": "online",

        "ai_provider": "Google Gemini",

        "model": os.getenv(
            "GEMINI_MODEL",
            "gemini-3.5-flash-lite"
        ),

        "api_key_configured": bool(
            os.getenv("GEMINI_API_KEY")
        ),

        "database": "SQLite",

        "security_modules": [

            "Intent DNA",

            "CAG-CRA",

            "Execution Twin"

        ]

    })


# ==========================================
# START SERVER
# ==========================================

if __name__ == "__main__":

    print("\n====================================")

    print("       AEGISGUARD AI v4.0")

    print("       AI RUNTIME SECURITY")

    print("====================================")

    print("AI Provider    : Google Gemini")

    print("Model          :",
          os.getenv("GEMINI_MODEL"))

    print("Database       : SQLite")

    print("Intent DNA     : ONLINE")

    print("CAG-CRA        : ONLINE")

    print("Execution Twin : ONLINE")

    print("====================================")

    print("http://127.0.0.1:8000")

    print("====================================\n")

    app.run(

        host="127.0.0.1",

        port=8000,

        debug=False

    )
