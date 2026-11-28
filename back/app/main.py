from fastapi import FastAPI

app = FastAPI(title="SpringZero")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
