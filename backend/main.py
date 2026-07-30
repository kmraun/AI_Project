# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api_routes import router

app = FastAPI(
    title="Intelligent Credit Card & Rewards Optimization Agent API",
    description="RAG + LangGraph agent for credit card reward optimization (Stage 1-3 capstone).",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # local demo only — restrict in a real deployment
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.get("/")
def root():
    return {"service": "credit-card-rewards-agent", "docs": "/docs"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
