from openai import OpenAI
from app.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
client = OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)
import json
import logging
logger = logging.getLogger(__name__)

def call_llm(prompt: str, model=None, response_format=None) -> str:
    if model is None:
        model = LLM_MODEL
    kwargs = {"model": model, "messages": [{"role":"user","content":prompt}]}
    if response_format:
        kwargs["response_format"] = response_format
    try:
        response = client.chat.completions.create(**kwargs)
        content = response.choices[0].message.content
        if content is None or content.strip() == "":
            raise ValueError("LLM returned empty content")
        logger.info(f"LLM response (first 200 chars): {content[:200]}")
        return content
    except Exception as e:
        logger.error(f"LLM call failed: {e}")
        raise  # 让上层感知失败
def build_classification_prompt(full_text: str, ref_mapping: dict) -> str:
    """
    构建分类提取提示词。
    full_text: 论文全文（已处理为纯文本，带引用标记如 [3] 等）
    ref_mapping: 字典，如 {"3": {"title": "Attention Is All You Need", "first_author": "Vaswani", "year": 2017}, ...}
    返回符合之前设计的 prompt 字符串。
    """
    # 将 ref_mapping 紧凑地打印为 JSON 字符串（不换行，节省 token）
    ref_json = json.dumps(ref_mapping, ensure_ascii=False)

    prompt = f"""你是一位严谨的学术文献分析助手。我将提供一篇论文的全文（包含小节标题），以及我已经标出的引用编号和对应的文献列表。

**文献映射表**（ref_id → 文献信息）：
{ref_json}

**论文全文**（Markdown格式，引用以 [N] 标记）：
{full_text}

请完成以下任务：
1. 仔细阅读全文，定位文中对引用工作作出的**分类或分组**。这些分类通常集中出现在“相关工作”（Related Work）一节的小标题下，但也可能分散在引言、方法或讨论部分的段落中。请同时捕捉显式分类（小标题）和隐式分类（表述如“一类方法...另一类方法...”）。
2. 对于每个分类，提取以下信息，并严格按照下方 JSON 结构输出：
   - **name**: 分类的名称。优先使用原文的小标题；若无明确小标题，请用简洁的英文或中文短语归纳（如“基于注意力的方法”）。
   - **description**: 用1-2句话描述该类工作的共同特点（可以直接摘抄或总结原文相关表述）。
   - **ref_ids**: 属于该分类的引用编号列表，以整数数组给出，例如 [3, 7, 12]。同一个引用可以属于多个分类，这是允许的。
   - **evidence**: 原文中支持该分类的关键句子或短语（可选，但建议提供）。

3. 输出必须是一个严格的 JSON 对象，不要包含任何注释、额外文字或Markdown标记。格式如下：
{{
  "categories": [
    {{
      "name": "...",
      "description": "...",
      "ref_ids": [1, 2, 3],
      "evidence": "..."
    }},
    ...
  ]
}}

现在请开始分析并输出 JSON。"""
    return prompt
def call_llm(prompt: str, model=None, response_format=None) -> str:
    if model is None:
        model = LLM_MODEL
    kwargs = {"model": model, "messages": [{"role":"user","content":prompt}]}
    if response_format:
        kwargs["response_format"] = response_format
    response = client.chat.completions.create(**kwargs)
    return response.choices[0].message.content

def normalize_references(refs: list) -> list:
    if not refs:
        return []   # 无引用时直接返回空列表，不调用 LLM
    prompt = f"标准化以下参考文献列表，为每条输出 JSON（title, first_author, year）:\n{refs}"
    result = call_llm(prompt)
    if not result:
        raise ValueError("LLM returned empty for normalize_references")
    try:
        return json.loads(result)
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse LLM JSON: {result}")
        raise ValueError(f"Invalid JSON from LLM: {e}")

def classify_citations_with_llm(full_text: str, ref_mapping: dict) -> list:
    prompt = build_classification_prompt(full_text, ref_mapping)
    result = call_llm(prompt, model=LLM_MODEL)
    return json.loads(result)