import tempfile
import os
from fastapi import APIRouter, UploadFile, File, BackgroundTasks
import uuid
from app.services.parser import process_pdf_pipeline
from pydantic import BaseModel
from typing import List, Dict, Any
from app.services.graph_service import neo4j_client
import logging
logger = logging.getLogger(__name__)
router = APIRouter()
task_store = {}

def run_processing(task_id: str, pdf_path: str):
    try:
        task_store[task_id]["status"] = "PROCESSING"
        result = process_pdf_pipeline(pdf_path)
        task_store[task_id]["status"] = "SUCCESS"
        task_store[task_id]["result"] = result
    except Exception as e:
        import traceback
        traceback.print_exc()
        task_store[task_id]["status"] = "FAILURE"
        task_store[task_id]["error"] = str(e)
    finally:
        # 清理临时文件
        if os.path.exists(pdf_path):
            os.remove(pdf_path)


@router.post("/upload")
async def upload_paper(file: UploadFile = File(...), background_tasks: BackgroundTasks = None):
    # 使用系统临时目录
    suffix = os.path.splitext(file.filename)[1] if file.filename else ".pdf"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await file.read())
        file_path = tmp.name  # 类似 C:\Users\...\AppData\Local\Temp\tmp1234.pdf

    task_id = str(uuid.uuid4())
    task_store[task_id] = {"status": "PENDING", "result": None, "error": None}

    background_tasks.add_task(run_processing, task_id, file_path)
    return {"task_id": task_id, "status": "PENDING"}


@router.get("/status/{task_id}")
async def get_task_status(task_id: str):
    task = task_store.get(task_id)
    if not task:
        return {"error": "Task ID not found"}
    if task["status"] == "SUCCESS":
        return {"task_id": task_id, "status": "SUCCESS", "result": task["result"]}
    elif task["status"] == "FAILURE":
        return {"task_id": task_id, "status": "FAILURE", "error": task["error"]}
    else:
        return {"task_id": task_id, "status": task["status"]}


class ReferenceItem(BaseModel):
    title: str
    first_author: str
    year: int

class ManualResultPayload(BaseModel):
    paper_title: str
    references: List[ReferenceItem]
    categories: Dict[str, Any]   # 例如 {"categories": [...]}

@router.post("/manual")
async def manual_submit(data: ManualResultPayload):
    task_id = str(uuid.uuid4())
    task_store[task_id] = {
        "status": "SUCCESS",
        "result": data.dict(),
        "error": None
    }

    # 异步写入 Neo4j（避免阻塞响应，可以使用 BackgroundTasks 或直接同步，但数据量小，同步也可）
    try:
        neo4j_client.add_paper_tree(
            paper_title=data.paper_title,
            categories=data.categories,      # 已经是 dict，包含 "categories" 键
            references=[ref.dict() for ref in data.references]
        )
    except Exception as e:
        logger.error(f"Failed to write to Neo4j for task {task_id}: {e}", exc_info=True)
        # 不改变任务状态，只记录日志

    return {"task_id": task_id, "status": "SUCCESS"}