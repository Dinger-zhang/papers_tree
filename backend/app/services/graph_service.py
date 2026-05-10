# app/services/graph_service.py
import logging
from neo4j import GraphDatabase
from app.config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD

logger = logging.getLogger(__name__)

class Neo4jClient:
    def __init__(self):
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

    def close(self):
        self.driver.close()

    def add_paper_tree(self, paper_title: str, categories: dict, references: list):
        """
        将一篇论文的分类树写入 Neo4j。
        categories: 格式为 {"categories": [{"name":..., "description":..., "ref_ids":[...], "evidence":...}]}
        references: 列表，每个元素为 {"title":..., "first_author":..., "year":...}
        """
        with self.driver.session() as session:
            # 1. 创建论文节点
            result = session.run(
                "MERGE (p:Paper {title: $title}) ON CREATE SET p.created_at = datetime() RETURN id(p) AS paper_id",
                title=paper_title
            )
            paper_record = result.single()
            if not paper_record:
                raise RuntimeError("Failed to create Paper node")
            paper_id = paper_record["paper_id"]

            # 2. 遍历分类，创建分类节点，并建立 PAPER_HAS_CATEGORY 关系
            for cat in categories.get("categories", []):
                cat_name = cat["name"]
                cat_desc = cat.get("description", "")
                # 分类节点（名称可能重复，这里用 MERGE）
                session.run(
                    "MERGE (c:Category {name: $name}) ON CREATE SET c.description = $desc",
                    name=cat_name, desc=cat_desc
                )
                # 论文 -> 分类
                session.run(
                    "MATCH (p:Paper) WHERE id(p) = $pid MATCH (c:Category {name: $name}) "
                    "MERGE (p)-[:HAS_CATEGORY]->(c)",
                    pid=paper_id, name=cat_name
                )

                # 3. 处理该分类下的引用文献
                for ref_id in cat.get("ref_ids", []):
                    # ref_id 是整数，从 1 开始，对应 references 列表的索引 (ref_id-1)
                    if ref_id - 1 >= len(references):
                        logger.warning(f"Reference id {ref_id} out of range, skipped")
                        continue
                    ref_info = references[ref_id - 1]
                    ref_title = ref_info.get("title", "")
                    ref_author = ref_info.get("first_author", "")
                    ref_year = ref_info.get("year", 0)

                    # 创建或合并文献节点（使用标题作为去重键）
                    session.run(
                        "MERGE (r:Reference {title: $title}) "
                        "ON CREATE SET r.first_author = $author, r.year = $year",
                        title=ref_title, author=ref_author, year=ref_year
                    )
                    # 分类 -> 引用 (BELONGS_TO 关系，带上证据句子)
                    evidence = cat.get("evidence", "")
                    session.run(
                        "MATCH (c:Category {name: $cat_name}) "
                        "MATCH (r:Reference {title: $ref_title}) "
                        "MERGE (c)-[:INCLUDES {evidence: $evidence}]->(r)",
                        cat_name=cat_name, ref_title=ref_title, evidence=evidence
                    )
                    # 可选：论文直接引用文献的关系（CITES）
                    session.run(
                        "MATCH (p:Paper) WHERE id(p) = $pid "
                        "MATCH (r:Reference {title: $ref_title}) "
                        "MERGE (p)-[:CITES]->(r)",
                        pid=paper_id, ref_title=ref_title
                    )

            logger.info(f"Successfully wrote paper '{paper_title}' to Neo4j")

# 单例客户端（可选）
neo4j_client = Neo4jClient()