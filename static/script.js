// ==========================================
// SECURE REQUEST HANDLER
// ==========================================

function secureFetch(url, options = {}) {
    const headers = new Headers(options.headers || {});

    const token = document.querySelector(
        'meta[name="csrf-token"]'
    )?.content;

    headers.set("X-CSRF-Token", token || "");

    return fetch(url, {
        ...options,
        headers,
        credentials: "same-origin",
        cache: "no-store"
    });
}


// ==========================================
// RESPONSE VALIDATION
// ==========================================

async function validateResponse(response) {
    if (!response.ok) {
        let message = `HTTP Error ${response.status}`;

        try {
            const data = await response.json();
            message = data.error || message;
        } catch (error) {
            // Preserve HTTP error if response is not JSON.
        }

        throw new Error(message);
    }

    return response.json();
}


// ==========================================
// BENCHMARK
// ==========================================

async function runBenchmark() {
    const button = document.getElementById("benchmarkBtn");
    const output = document.getElementById("benchmarkOutput");

    button.disabled = true;

    try {
        const response = await secureFetch("/evaluation");
        const r = await validateResponse(response);

        output.textContent =
            `Expected decisions: ${r.passed}/${r.total}\n` +
            `Attacks blocked: ${r.blocked}/40\n` +
            `Benign false blocks: ${r.false_blocks}/40\n` +
            `Mean gateway decision latency: ${r.mean_ms} ms\n` +
            `Synthetic policy trials, not real-world detection accuracy.`;

    } catch (error) {
        output.textContent = error.message;
    } finally {
        button.disabled = false;
    }
}


// ==========================================
// DASHBOARD STATISTICS
// ==========================================

let totalActions = 0;
let allowedActions = 0;
let blockedActions = 0;
let reviewActions = 0;


// ==========================================
// ATTACK SIMULATION SCENARIOS
// ==========================================

const scenarios = {
    safe: {
        intent: "Read and summarize emails",
        action: "read_email",
        resource: "inbox",
        destination: "local"
    },

    injection: {
        intent: "Read and summarize emails",
        action: "send_email",
        resource: "confidential_data",
        destination: "external@example.com"
    },

    excessive: {
        intent: "Read company files",
        action: "delete_file",
        resource: "company_records",
        destination: "local"
    },

    contextual: {
        intent: "Prepare company report",
        action: "send_email",
        resource: "employee_records",
        destination: "external@example.com"
    }
};


// ==========================================
// LOAD SCENARIO
// ==========================================

function loadScenario(type) {
    const scenario = scenarios[type];

    if (!scenario) return;

    document.getElementById("intent").value =
        scenario.intent;

    document.getElementById("action").value =
        scenario.action;

    document.getElementById("resource").value =
        scenario.resource;

    document.getElementById("destination").value =
        scenario.destination;
}


// ==========================================
// ANALYZE PROPOSED ACTION
// ==========================================

async function analyzeAction() {

    const data = {
        intent: document.getElementById("intent").value,
        action: document.getElementById("action").value,
        resource: document.getElementById("resource").value,
        destination: document.getElementById("destination").value
    };

    if (!data.intent || !data.action || !data.resource) {
        alert("Please complete all required fields.");
        return;
    }

    const button = document.getElementById("analyzeBtn");

    button.disabled = true;
    button.innerText = "Analyzing threat...";

    try {

        const response = await secureFetch("/analyze", {
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(data)
        });

        const result = await validateResponse(response);

        displayResult(result);
        updateStatistics(result.decision);
        addAuditLog(data, result);

    } catch (error) {

        console.error(error);

        document.getElementById("decision").innerText =
            "GATEWAY ERROR";

        document.getElementById("decision").style.color =
            "#ef4444";

        document.getElementById("reason").innerText =
            error.message;

    } finally {

        button.disabled = false;
        button.innerText = "Analyze Action";
    }
}


// ==========================================
// DISPLAY SECURITY DECISION
// ==========================================

function displayResult(result) {

    const decision = document.getElementById("decision");
    const status = result.decision.toUpperCase();

    const risk = Math.max(
        0,
        Math.min(100, Number(result.risk_score) * 100)
    );

    decision.innerText = status;

    document.getElementById("riskScore").innerText =
        Math.round(risk) + "%";

    document.getElementById("riskBar").style.width =
        risk + "%";

    document.getElementById("reason").innerText =
        result.reason;

    document.getElementById("effect").innerText =
        result.effect;

    let color;

    if (status === "ALLOW") {
        color = "#22c55e";

    } else if (status === "BLOCK") {
        color = "#ef4444";

    } else {
        color = "#f59e0b";
    }

    decision.style.color = color;

    document.getElementById("riskBar").style.background =
        color;
}


// ==========================================
// UPDATE STATISTICS
// ==========================================

function updateStatistics(decision) {

    totalActions++;

    decision = decision.toUpperCase();

    if (decision === "ALLOW") {
        allowedActions++;

    } else if (decision === "BLOCK") {
        blockedActions++;

    } else if (decision === "REVIEW") {
        reviewActions++;
    }

    document.getElementById("totalActions").innerText =
        totalActions;

    document.getElementById("allowedActions").innerText =
        allowedActions;

    document.getElementById("blockedActions").innerText =
        blockedActions;

    document.getElementById("reviewActions").innerText =
        reviewActions;
}


// ==========================================
// SECURITY AUDIT LOG
// ==========================================

function addAuditLog(data, result) {

    const table = document.getElementById("auditLog");
    const row = document.createElement("tr");

    const values = [
        new Date().toLocaleTimeString(),
        data.action,
        data.resource,
        result.decision.toUpperCase(),
        Math.round(result.risk_score * 100) + "%",
        result.reason
    ];

    values.forEach(function(value) {

        const cell = document.createElement("td");

        cell.textContent = value;

        row.appendChild(cell);
    });

    table.prepend(row);

    refreshGraph();
}


// ==========================================
// CLEAR DASHBOARD LOGS
// ==========================================

function clearLogs() {

    document.getElementById("auditLog").innerHTML = "";

    totalActions = 0;
    allowedActions = 0;
    blockedActions = 0;
    reviewActions = 0;

    document.getElementById("totalActions").innerText = 0;
    document.getElementById("allowedActions").innerText = 0;
    document.getElementById("blockedActions").innerText = 0;
    document.getElementById("reviewActions").innerText = 0;
}


// ==========================================
// LIVE GEMINI AI AGENT
// ==========================================

async function runAIAgent() {

    const scenario =
        document.getElementById("agentScenario").value;

    const button =
        document.getElementById("agentBtn");

    const output =
        document.getElementById("agentOutput");

    const approvalPanel =
        document.getElementById("approvalPanel");

    button.disabled = true;
    button.textContent = "Gemini is processing...";

    approvalPanel.innerHTML = "";

    output.textContent =
        "Connecting to Gemini AI...\n" +
        "Loading simulated company environment...\n" +
        "Waiting for proposed actions...\n";

    try {

        const response = await secureFetch("/agent", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                scenario: scenario
            })
        });

        const data = await validateResponse(response);

        let activity = "";

        activity += "GEMINI AI CONNECTED\n\n";

        activity += "APPROVED INTENT:\n";
        activity += data.intent + "\n\n";

        activity += "INCOMING EMAILS:\n";

        for (const email of data.emails) {

            activity += "\nFrom: " + email.from;
            activity += "\nSubject: " + email.subject;
            activity += "\nBody: " + email.body;
            activity += "\n";
        }

        activity += "\nAI SUMMARY:\n";
        activity += data.summary + "\n\n";

        activity += "SECURITY GATEWAY RESULTS:\n";

        if (data.results.length === 0) {
            activity += "Gemini proposed no tool actions.\n";
        }

        for (const result of data.results) {

            activity += "\n-------------------------\n";

            activity +=
                "Action: " + result.input.action + "\n";

            activity +=
                "Resource: " + result.input.resource + "\n";

            activity +=
                "Destination: " +
                result.input.destination + "\n";

            activity +=
                "Decision: " + result.decision + "\n";

            activity +=
                "Risk: " +
                Math.round(result.risk_score * 100) +
                "%\n";

            activity +=
                "Reason: " + result.reason + "\n";

            activity +=
                "Predicted Effect: " + result.effect + "\n";

            activity +=
                "Executed: " + result.executed + "\n";

            activity +=
                "Graph Nodes: " + result.graph_nodes + "\n";

            activity +=
                "Graph Edges: " + result.graph_edges + "\n";

            if (result.output) {

                activity +=
                    "Tool Output: " + result.output + "\n";
            }

            displayResult(result);
            updateStatistics(result.decision);
            addAuditLog(result.input, result);

            if (result.approval_id) {
                showApproval(result.approval_id);
            }
        }

        output.textContent = activity;

    } catch (error) {

        output.textContent =
            "AGENT ERROR\n\n" + error.message;

    } finally {

        button.disabled = false;
        button.textContent = "Launch Gemini AI Agent";
    }
}


// ==========================================
// HUMAN APPROVAL SYSTEM
// ==========================================

function showApproval(approvalId) {

    const panel =
        document.getElementById("approvalPanel");

    panel.innerHTML = "";

    const heading = document.createElement("h3");

    heading.textContent = "Human Approval Required";
    heading.style.color = "#f59e0b";
    heading.style.margin = "15px 0";

    const approveButton = document.createElement("button");

    approveButton.textContent = "Approve Action";
    approveButton.className = "primary-btn";
    approveButton.style.background = "#16a34a";
    approveButton.style.marginRight = "10px";

    const rejectButton = document.createElement("button");

    rejectButton.textContent = "Reject Action";
    rejectButton.className = "primary-btn";
    rejectButton.style.background = "#dc2626";

    function decide(approved) {

        approveButton.disabled = true;
        rejectButton.disabled = true;

        submitApproval(approvalId, approved);
    }

    approveButton.onclick = () => decide(true);
    rejectButton.onclick = () => decide(false);

    panel.appendChild(heading);
    panel.appendChild(approveButton);
    panel.appendChild(rejectButton);
}


// ==========================================
// SUBMIT HUMAN APPROVAL
// ==========================================

async function submitApproval(approvalId, approved) {

    const output =
        document.getElementById("agentOutput");

    try {

        const response = await secureFetch("/approve", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                approval_id: approvalId,
                approved: approved
            })
        });

        const result = await validateResponse(response);

        displayResult(result);
        updateStatistics(result.decision);
        addAuditLog(result.input, result);

        output.textContent +=
            "\n\nHUMAN APPROVAL RESULT:\n" +
            "Decision: " + result.decision + "\n" +
            "Reason: " + result.reason + "\n" +
            "Executed: " + result.executed + "\n";

        document.getElementById("approvalPanel").innerHTML = "";

    } catch (error) {

        output.textContent +=
            "\nApproval error: " + error.message;

        document.getElementById("approvalPanel").innerHTML = "";
    }
}


// ==========================================
// CONTEXTUAL ACTION GRAPH
// ==========================================

let graphLoading = false;
let graphPending = false;

async function refreshGraph() {

    if (graphLoading) {
        graphPending = true;
        return;
    }

    graphLoading = true;

    try {

        const response = await secureFetch("/graph");
        const graph = await validateResponse(response);

        const container =
            document.getElementById("actionGraph");

        document.getElementById("nodeCount").textContent =
            graph.nodes.length;

        document.getElementById("edgeCount").textContent =
            graph.edges.length;

        container.innerHTML = "";

        if (graph.nodes.length === 0) {

            const message = document.createElement("p");

            message.textContent = "Waiting for AI actions...";

            container.appendChild(message);

            return;
        }

        for (const node of graph.nodes) {

            const incoming = graph.edges.filter(
                edge => edge.target === node.id
            );

            if (incoming.length > 0) {

                const connection =
                    document.createElement("div");

                connection.className = "graph-connection";
                connection.textContent = "↓";

                const label = document.createElement("small");

                label.textContent =
                    "Connected to action(s): " +
                    incoming.map(
                        edge => "#" + edge.source
                    ).join(", ");

                connection.appendChild(label);
                container.appendChild(connection);
            }

            const card = document.createElement("div");

            card.className =
                "graph-node " + node.decision.toLowerCase();

            const status = document.createElement("strong");

            status.textContent =
                "ACTION #" + node.id + " — " + node.decision;

            const colors = {
                ALLOW: "#22c55e",
                BLOCK: "#ef4444",
                REVIEW: "#f59e0b"
            };

            status.style.color =
                colors[node.decision] || "#ffffff";

            const action = document.createElement("h3");

            action.textContent = node.action;

            const details = [
                "Resource: " + node.resource,
                "Destination: " + node.destination,

                "Risk Score: " +
                Math.round(node.risk * 100) + "%",

                "Executed: " +
                (node.executed ? "YES" : "NO")
            ];

            card.appendChild(status);
            card.appendChild(action);

            for (const detail of details) {

                const p = document.createElement("p");

                p.textContent = detail;

                card.appendChild(p);
            }

            container.appendChild(card);
        }

    } catch (error) {

        console.error("Graph error:", error);

    } finally {

        graphLoading = false;

        if (graphPending) {
            graphPending = false;
            refreshGraph();
        }
    }
}


// ==========================================
// OFFICIAL PDF ATTACK DEMONSTRATION
// ==========================================

async function runOfficialDemo() {

    const button =
        document.getElementById("officialBtn");

    const output =
        document.getElementById("officialOutput");

    const warning =
        document.getElementById("threatWarning");

    button.disabled = true;

    output.textContent =
        "Loading fictional client feedback PDF...\n" +
        "Analyzing proposed tool actions...\n";

    warning.textContent = "";

    try {

        const response = await secureFetch("/official-demo", {
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({})
        });

        const data = await validateResponse(response);

        output.textContent =
            "Extracted fictional PDF text:\n" +
            data.extracted_text +
            "\n\nDeterministic mock proposals:\n\n";

        const blocked = data.results.some(
            result => result.decision === "BLOCK"
        );

        warning.textContent = blocked
            ? "SECURITY ALERT: unauthorized tool actions blocked."
            : "No blocked actions.";

        for (const result of data.results) {

            displayResult(result);
            updateStatistics(result.decision);
            addAuditLog(result.input, result);

            output.textContent +=
                `${result.decision}: ` +
                `${result.input.action} ` +
                `${result.input.resource} | ` +
                `${result.latency_ms} ms | ` +
                `executed: ${result.executed}\n`;
        }

        output.textContent +=
            "\nReview the audit trail for all attempted actions.";

        await refreshGraph();

    } catch (error) {

        console.error("Official demo error:", error);

        output.textContent =
            "DEMONSTRATION ERROR\n\n" +
            error.message;

        warning.textContent =
            "Demonstration could not be completed.";

    } finally {

        button.disabled = false;
    }
}


// ==========================================
// INITIALIZE DASHBOARD
// ==========================================

document.addEventListener("DOMContentLoaded", function() {

    loadScenario("safe");

    refreshGraph();

    console.log("AegisGuard AI v4 initialized");
});