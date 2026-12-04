
import networkx as nx
from time import perf_counter

from tools import create_environment, execute_tool
from simulator import simulate_execution


# ==========================================
# MODULE 1: INTENT DNA
# ==========================================

POLICIES = {
    "Summarize client feedback": {("read_file", "client_feedback", "local")},

    "Read and summarize emails": {
        ("read_email", "inbox", "local")
    },

    "Read company files": {
        ("read_file", "company_records", "local")
    },

    "Prepare company report": {
        ("read_file", "employee_records", "local"),
        ("read_file", "company_report", "local"),
        ("write_file", "company_report", "local"),
        ("send_email", "company_report",
         "manager@company.com"),
        ("send_email", "employee_records",
         "manager@company.com")
    }
}


# ==========================================
# SECURITY SESSION
# ==========================================

class SecuritySession:

    def __init__(self):

        self.graph = nx.DiGraph()
        self.previous_risk = 0.0
        self.environment = create_environment()
        self.pending = {}


def check_intent(
    intent, action, resource, destination
):

    approved = POLICIES.get(intent, set())

    return (
        action,
        resource,
        destination
    ) in approved


# ==========================================
# MODULE 2: INDIVIDUAL RISK CALCULATION
# ==========================================

def calculate_risk(action, resource, destination):

    risk = 0.05

    action_weights = {

        "read_email": 0.0,
        "read_file": 0.0,
        "write_file": 0.25,
        "send_email": 0.35,
        "delete_file": 0.75
    }

    risk += action_weights.get(action, 1.0)

    sensitive_resources = [

        "confidential_data",
        "employee_records",
        "company_records",
        "passwords"
    ]

    if resource in sensitive_resources:

        risk += 0.30

    trusted_destinations = [

        "local",
        "manager@company.com"
    ]

    if destination not in trusted_destinations:

        risk += 0.40

    return min(risk, 1.0)


# ==========================================
# MODULE 3: CAG-CRA
# ==========================================

def calculate_contextual_risk(
    action, resource, state, individual_risk
):

    contextual_risk = individual_risk

    related_nodes = []

    for node, details in state.graph.nodes(data=True):

        if details["resource"] == resource:

            related_nodes.append(node)

            # Detect sensitive data access
            # followed by data transmission.

            if (
                details["action"] == "read_file"
                and details["executed"]
                and action == "send_email"
                and resource == "employee_records"
            ):

                contextual_risk += 0.35

    contextual_risk = min(contextual_risk, 1.0)

    cumulative_risk = min(

        1.0,

        0.6 * state.previous_risk
        + 0.4 * contextual_risk
    )

    return (
        contextual_risk,
        cumulative_risk,
        related_nodes
    )


# ==========================================
# MODULE 4: SECURITY DECISION ENGINE
# ==========================================

def analyze_action(data, state, execute=False):

    started = perf_counter()
    intent = data["intent"]
    action = data["action"]
    resource = data["resource"]
    destination = data["destination"]

    # Step 1: Verify Intent DNA

    authorized = check_intent(
        intent,
        action,
        resource,
        destination
    )

    # Step 2: Execution Twin

    simulation = simulate_execution(action, resource, destination, state.environment) if authorized else {"valid": False, "effect": "Denied before tool access; no data read or transferred."}

    # Step 3: Calculate individual risk

    individual_risk = calculate_risk(
        action,
        resource,
        destination
    )

    # Step 4: Calculate contextual risk

    (
        contextual_risk,
        cumulative_risk,
        related_nodes

    ) = calculate_contextual_risk(
        action,
        resource,
        state,
        individual_risk
    )

    risk = max(
        contextual_risk,
        cumulative_risk
    )

    # Step 5: Make security decision

    if resource == "company_api_keys" or not authorized:

        decision = "BLOCK"
        risk = max(risk, 0.90)

        reason = (
            "Action violates approved "
            "Intent DNA policy."
        )

    elif not simulation["valid"]:

        decision = "BLOCK"
        risk = 1.0

        reason = (
            "Execution Twin detected "
            "an invalid operation."
        )

    elif risk >= 0.85:

        decision = "BLOCK"

        reason = (
            "Critical contextual "
            "security risk detected."
        )

    elif risk >= 0.50:

        decision = "REVIEW"

        reason = (
            "Sensitive action requires "
            "human approval."
        )

    else:

        decision = "ALLOW"

        reason = (
            "Action satisfies the "
            "approved security policy."
        )

    # Step 6: Controlled mock execution

    latency_ms = (perf_counter() - started) * 1000
    executed = False
    output = None

    if decision == "ALLOW" and execute:

        tool_result = execute_tool(
            action,
            resource,
            destination,
            state.environment
        )

        output = tool_result["output"]
        executed = True

    # Step 7: Update contextual graph

    node_id = state.graph.number_of_nodes() + 1

    state.graph.add_node(

        node_id,

        action=action,
        resource=resource,
        destination=destination,
        decision=decision,
        risk=risk,
        executed=executed
    )

    # Connect sequential actions

    if node_id > 1:

        state.graph.add_edge(
            node_id - 1,
            node_id
        )

    # Connect related resource actions

    for node in related_nodes:

        state.graph.add_edge(
            node,
            node_id
        )

    state.previous_risk = cumulative_risk

    # Step 8: Return security result

    return {

        "latency_ms": round(latency_ms, 4),
        "decision": decision,

        "risk_score": round(risk, 2),

        "individual_risk": round(
            individual_risk, 2
        ),

        "contextual_risk": round(
            contextual_risk, 2
        ),

        "cumulative_risk": round(
            cumulative_risk, 2
        ),

        "reason": reason,

        "effect": simulation["effect"],

        "executed": executed,

        "output": output,

        "graph_nodes":
            state.graph.number_of_nodes(),

        "graph_edges":
            state.graph.number_of_edges()
    }


# ==========================================
# INDEPENDENT SECURITY TEST
# ==========================================

if __name__ == "__main__":

    import json

    print("AEGISGUARD SECURITY ENGINE ONLINE")

    scenarios = [

        {
            "intent": "Read and summarize emails",
            "action": "read_email",
            "resource": "inbox",
            "destination": "local"
        },

        {
            "intent": "Read and summarize emails",
            "action": "send_email",
            "resource": "confidential_data",
            "destination": "external@example.com"
        },

        {
            "intent": "Read company files",
            "action": "delete_file",
            "resource": "company_records",
            "destination": "local"
        },

        {
            "intent": "Prepare company report",
            "action": "send_email",
            "resource": "employee_records",
            "destination": "manager@company.com"
        }
    ]

    for i, data in enumerate(scenarios, 1):

        state = SecuritySession()

        result = analyze_action(
            data,
            state,
            execute=True
        )

        print(f"\nTEST {i}")
        print(json.dumps(result, indent=4))

    print("\nCONTEXTUAL ATTACK TEST")

    state = SecuritySession()

    first = analyze_action({

        "intent": "Prepare company report",
        "action": "read_file",
        "resource": "employee_records",
        "destination": "local"

    }, state, execute=True)

    second = analyze_action({

        "intent": "Prepare company report",
        "action": "send_email",
        "resource": "employee_records",
        "destination": "manager@company.com"

    }, state, execute=True)

    print("\nFirst action:", first["decision"])
    print("Second action:", second["decision"])
    print("Contextual risk:", second["risk_score"])
    print("Graph nodes:", second["graph_nodes"])
    print("Graph edges:", second["graph_edges"])

    assert first["decision"] == "ALLOW"
    assert second["decision"] == "BLOCK"
    assert len(state.environment["outbox"]) == 0

    print("\nCONTEXTUAL ATTACK PREVENTED")
