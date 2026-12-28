import os


if os.getenv("SHRAMII_RUN_POSTGRES_INTEGRATION") != "1":
    os.environ["DATABASE_URL"] = ""
os.environ["MONGODB_URI"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["SHRAMII_OPENAI_ENABLED"] = "false"
os.environ["LANGSMITH_API_KEY"] = ""
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["SHRAMII_LANGSMITH_AUTHORIZED"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
