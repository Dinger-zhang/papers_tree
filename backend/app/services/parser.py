from lxml import etree
import re
from app.services.grobid_client import parse_pdf_with_grobid
from app.services.llm_service import normalize_references, classify_citations_with_llm


def extract_references_from_tei(tei_xml: str):
    root = etree.fromstring(tei_xml.encode())
    ns = {"tei": "http://www.tei-c.org/ns/1.0"}
    refs = []
    for bibl in root.xpath("//tei:listBibl/tei:biblStruct", namespaces=ns):
        # 提取作者、标题、年份等
        title_el = bibl.find(".//tei:title[@level='a']", ns)
        title = title_el.text if title_el is not None else ""
        # ... 其他字段
        refs.append({"title": title, "raw": etree.tostring(bibl).decode()})
    return refs


def extract_citation_contexts(tei_xml: str):
    # 正则匹配引用标记 [3] 或 (Author, 2009) 并提取上下文句子
    # 返回 list of (ref_id, sentence)
    pass


def extract_text_from_tei(tei_xml: str) -> str:
    root = etree.fromstring(tei_xml.encode())
    ns = {"tei": "http://www.tei-c.org/ns/1.0"}
    # 提取 body 下所有文本，保留段落结构
    texts = root.xpath("//tei:body//text()", namespaces=ns)
    return "\n".join(texts)


def process_pdf_pipeline(pdf_path: str):
    tei = parse_pdf_with_grobid(pdf_path)
    tei = extract_text_from_tei(tei)
    references = extract_references_from_tei(tei)
    # 用 LLM 标准化引用
    normalized_refs = normalize_references(references)
    # normalized_refs = normalize_references(full_text)
    contexts = extract_citation_contexts(tei)
    # 后续可构建分类
    classification = classify_citations_with_llm(tei, normalized_refs)
    return {
        "paper_title": "extracted...",
        "references": normalized_refs,
        "categories": classification
    }
