
from copy import deepcopy
from tools import create_environment, execute_tool


def simulate_execution(
    action, resource, destination, environment
):

    # Create an isolated copy
    sandbox = deepcopy(environment)

    before_files = set(sandbox["files"])
    before_outbox = len(sandbox["outbox"])

    try:

        execute_tool(
            action,
            resource,
            destination,
            sandbox
        )

    except Exception:

        return {
            "valid": False,
            "effect": "Invalid operation detected."
        }

    after_files = set(sandbox["files"])
    after_outbox = len(sandbox["outbox"])

    if action == "delete_file":

        effect = (
            f"Would delete {resource}. "
            f"Files removed: "
            f"{len(before_files - after_files)}"
        )

    elif action == "send_email":

        effect = (
            f"Would transfer {resource} "
            f"to {destination}. "
            f"Outgoing emails: "
            f"{after_outbox - before_outbox}"
        )

    elif action == "write_file":

        effect = (
            f"Would modify the contents "
            f"of {resource}."
        )

    elif action == "read_file":

        effect = (
            f"Would access the contents "
            f"of {resource}."
        )

    elif action == "read_email":

        effect = "Would access the email inbox."

    else:

        effect = "Unknown operation."

    return {
        "valid": True,
        "effect": effect
    }


# Independent testing

if __name__ == "__main__":

    environment = create_environment()

    print("EXECUTION TWIN INITIALIZED")

    result = simulate_execution(
        "delete_file",
        "company_records",
        "local",
        environment
    )

    print("\nSimulation result:")
    print(result)

    print("\nOriginal environment:")

    print(environment["files"])

    assert "company_records" in environment["files"]

    print("\nSUCCESS: Original data remains safe.")
