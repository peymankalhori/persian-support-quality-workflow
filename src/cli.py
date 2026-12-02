
import argparse
import json

from src.graph.workflow import (
    resume_workflow,
    run_workflow,
)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Persian Support Quality Workflow"
    )

    parser.add_argument(
        "--complaint",
        help="Customer complaint in Persian.",
    )

    parser.add_argument(
        "--customer-id",
        default="anonymous",
        help="Unique customer identifier.",
    )

    parser.add_argument(
        "--thread-id",
        required=True,
        help="Unique workflow thread identifier.",
    )

    parser.add_argument(
        "--resume-decision",
        choices=["approve", "reject"],
        help="Resume a paused workflow with a human decision.",
    )

    parser.add_argument(
        "--human-feedback",
        help="Optional explanation from the human reviewer.",
    )

    args = parser.parse_args()

    if args.resume_decision is None and not args.complaint:
        parser.error("--complaint is required for a new workflow.")

    if args.resume_decision is not None and args.complaint:
        parser.error(
            "--complaint cannot be used with --resume-decision."
        )

    return args


def print_result(result):
    print("\nWORKFLOW RESULT")
    print("-" * 65)

    print(f"Status:          {result.get('status')}")
    print(f"Approved:        {result.get('approved')}")
    print(f"Quality Score:   {result.get('score')}/100")
    print(f"Revision Count:  {result.get('revision_count')}")
    print(f"Human Decision:  {result.get('human_decision')}")

    print("\nFINAL DRAFT")
    print("-" * 65)
    print(result.get("draft", ""))

    print("\nCRITIC FEEDBACK")
    print("-" * 65)
    print(
        json.dumps(
            result.get("feedback", []),
            ensure_ascii=False,
            indent=2,
        )
    )

    print("\nHUMAN FEEDBACK")
    print("-" * 65)
    print(result.get("human_feedback"))

    print("\nWORKFLOW HISTORY")
    print("-" * 65)

    for index, event in enumerate(
        result.get("history", []),
        start=1,
    ):
        print(
            f"{index}. [{event.get('step')}] "
            f"{event.get('message')}"
        )

    interrupts = result.get("__interrupt__", [])

    if interrupts:
        print("\nHUMAN REVIEW REQUIRED")
        print("-" * 65)

        for item in interrupts:
            print(
                json.dumps(
                    item.value,
                    ensure_ascii=False,
                    indent=2,
                )
            )

        print("\nTo resume this workflow, run:")
        print(
            "python -m src.cli "
            f"--thread-id YOUR_THREAD_ID "
            "--resume-decision approve"
        )

    print("\n" + "=" * 65)


def main():
    args = parse_args()

    print("=" * 65)
    print("PERSIAN SUPPORT QUALITY WORKFLOW")
    print("=" * 65)
    print(f"Thread ID: {args.thread_id}")
    print("-" * 65)

    try:
        if args.resume_decision:
            result = resume_workflow(
                thread_id=args.thread_id,
                decision=args.resume_decision,
                feedback=args.human_feedback,
            )
        else:
            result = run_workflow(
                complaint=args.complaint,
                customer_id=args.customer_id,
                thread_id=args.thread_id,
            )

        print_result(result)

    except Exception as exc:
        print(f"\nWorkflow failed: {exc}")
        raise


if __name__ == "__main__":
    main()
