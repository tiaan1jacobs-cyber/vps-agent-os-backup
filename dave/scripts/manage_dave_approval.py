import argparse
import json

from trulyblue_os.approval import apply_approval_action, read_approval_record


def main() -> None:
    parser = argparse.ArgumentParser(description="Change Dave approval workflow records in SQLite.")
    parser.add_argument("--db", default="data/trulyblue.sqlite", help="SQLite workflow database path")
    parser.add_argument("--approval-dir", help="Optional approval dashboard folder to rewrite after the action")
    subparsers = parser.add_subparsers(dest="command", required=True)

    for name in ["approve", "reject", "request_change", "send_back", "mark_posted", "mark_failed"]:
        sub = subparsers.add_parser(name)
        sub.add_argument("workflow_id")
        sub.add_argument("--actor", required=True)

    schedule = subparsers.add_parser("schedule")
    schedule.add_argument("workflow_id")
    schedule.add_argument("--actor", required=True)
    schedule.add_argument("--scheduled-for", required=True)

    show = subparsers.add_parser("show")
    show.add_argument("workflow_id")

    args = parser.parse_args()

    if args.command == "show":
        payload = read_approval_record(args.db, args.workflow_id)
    else:
        payload = apply_approval_action(
            args.db,
            args.workflow_id,
            action=args.command,
            actor=args.actor,
            scheduled_for=getattr(args, "scheduled_for", None),
            approval_dir=args.approval_dir,
        )

    print(json.dumps(payload, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
