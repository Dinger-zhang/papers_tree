from app.workers.celery_app import app
from app.services.parser import process_pdf_pipeline

@app.task(bind=True)
def process_paper_task(self, pdf_path: str):
    # 更新状态
    self.update_state(state="PROCESSING", meta={"step": "parsing"})
    result = process_pdf_pipeline(pdf_path)
    return result