
from src.ai.client import create_llm
from src.core.config import get_settings


def main():
    settings = get_settings()

    print("=" * 60)
    print("OPENROUTER CONNECTION TEST")
    print("=" * 60)

    print(f"Provider: OpenRouter")
    print(f"Model: {settings.openrouter_model}")

    if not settings.openrouter_api_key:
        print("ERROR: API key is missing.")
        return

    if not settings.openrouter_model:
        print("ERROR: Model name is missing.")
        return

    try:
        llm = create_llm(settings)

        response = llm.invoke(
            "فقط این جمله را به فارسی بنویس: اتصال موفق بود."
        )

        print("\nCONNECTION SUCCESSFUL")
        print("-" * 60)
        print(response.content)

    except Exception as exc:
        print("\nCONNECTION FAILED")
        print(f"Error: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
