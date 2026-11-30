import uuid
from langgraph.types import Command
from graph import graph

def run_app():
    print("=" * 65)
    print("  NovaTech Device Repair Lab - Interactive Customer & Approval CLI")
    print("=" * 65)
    print("Type your repair request (e.g. 'I am Ravi, 2 battery replacements for tomorrow').")
    print("Type 'quit' or 'exit' to stop.\n")

    while True:
        try:
            msg = input("\nCustomer (or 'quit'): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting session.")
            break

        if not msg:
            continue
        if msg.lower() in ("quit", "exit"):
            print("Session ended.")
            break

        # Generate a distinct thread_id per customer conversation thread
        thread_id = str(uuid.uuid4())
        config = {"configurable": {"thread_id": thread_id}}

        try:
            result = graph.invoke({"message": msg}, config)

            # Check if execution paused at the human-in-the-loop approval node
            if "__interrupt__" in result:
                interrupt_val = result["__interrupt__"][0].value
                booking = interrupt_val.get("booking") or interrupt_val.get("order", {})
                service_desc = booking.get("service") or booking.get("item", "service")

                print("\n" + "-" * 50)
                print(" [OWNER APPROVAL REQUEST]")
                print(f" Customer: {booking.get('name')}")
                print(f" Service : {booking.get('qty')} x {service_desc}")
                print(f" Date    : {booking.get('date')}")
                print(f" Express : {booking.get('express')}")
                print(f" Total   : Rs {booking.get('total')}")
                print("-" * 50)

                answer = input("OWNER: Approve this booking? (yes / no): ").strip()
                result = graph.invoke(Command(resume=answer), config)

            print("\nBot:", result.get("reply", "No reply generated."))

        except Exception as e:
            print(f"\nBot: Sorry, I couldn't process that booking. Please specify your name, service, and preferred date.")
            print(f"     (Validation note: {e})")

if __name__ == "__main__":
    run_app()
