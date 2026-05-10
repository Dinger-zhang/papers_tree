from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import paper

app = FastAPI(title="Citation Graph")

# 允许跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(paper.router, prefix="/api/paper")

@app.get("/")
def root():
    return {"message": "running"}