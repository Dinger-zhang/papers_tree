from fastapi import FastAPI
from app.api import paper

app = FastAPI(title="Citation Graph")
app.include_router(paper.router, prefix="/api/paper")

@app.get("/")
def root():
    return {"message": "running"}