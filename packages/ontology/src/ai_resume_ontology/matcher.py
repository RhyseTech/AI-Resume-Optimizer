import os
import re
from pathlib import Path
import yaml
from ai_resume_ontology.models import SkillNode, OntologyRelationship, NormalizedSkill, MatchResult

class OntologyEngine:
    def __init__(self, yaml_path: str = None):
        if not yaml_path:
            yaml_path = os.path.join(os.path.dirname(__file__), "skills.yaml")
        self.nodes = {}
        self.lookup = {} # lowercase alias/name -> node_id
        self._load(yaml_path)

    def _load(self, path: str):
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
            
        for node_id, info in data.items():
            rels = [OntologyRelationship(**r) for r in info.get("relationships", [])]
            node = SkillNode(
                id=node_id,
                canonical_name=info["name"],
                aliases=info.get("aliases", []),
                category=info.get("type", "unknown"),
                relationships=rels
            )
            self.nodes[node_id] = node
            
            # Populate fast lookup
            self.lookup[node.canonical_name.lower()] = node_id
            for alias in node.aliases:
                self.lookup[alias.lower()] = node_id
            # Also register the ID itself
            self.lookup[node_id.lower().replace("_", " ")] = node_id

    def normalize_term(self, raw_term: str, is_negated: bool = False, context: str = None, source: str = None, evidence: str = None) -> NormalizedSkill:
        term_clean = raw_term.strip()
        term_lower = term_clean.lower()
        
        # Version Extraction (e.g., Python 3.10)
        version = None
        version_match = re.search(r'\b(\d+(?:\.\d+)*\+?[a-z]*)\b', term_lower)
        if version_match:
            version_str = version_match.group(1)
            # Make sure it's not the entire term, e.g. 'C++' doesn't have a version, but 'Python 3' does
            # Actually C++ has '+' which isn't a digit start.
            base_term = term_clean[:version_match.start()].strip()
            if base_term:
                term_clean = base_term
                term_lower = base_term.lower()
                version = version_str

        # Ambiguity / False Positive Guards
        if term_lower == "amazon":
            return self._unknown(raw_term, is_negated, evidence, source)
        
        if term_lower == "go":
            if not context or not re.search(r'\b(golang|programming|developer|engineer|code)\b', context.lower()):
                # Likely ambiguous
                return self._ambiguous(raw_term, ["go"], is_negated, evidence, source)
                
        if term_lower == "r":
            if not context or not re.search(r'\b(programming|developer|analytics|statistics)\b', context.lower()):
                return self._ambiguous(raw_term, ["r"], is_negated, evidence, source)
                
        if term_lower == "spring":
            if re.search(r'\b(20\d\d)\b', raw_term): # e.g. Spring 2024
                return self._unknown(raw_term, is_negated, evidence, source)

        # Lookup
        node_id = self.lookup.get(term_lower)
        
        if not node_id:
            # Try stripping punctuation specifically for matching, EXCEPT for known punctuations like C++, C#, .NET
            if not any(x in term_clean for x in ["+", "#", "."]):
                stripped = re.sub(r'[^a-z0-9\s]', '', term_lower).strip()
                node_id = self.lookup.get(stripped)
                
        if node_id:
            node = self.nodes[node_id]
            # Determine relationship to canonical
            rel = "EXACT" if term_lower == node.canonical_name.lower() else "ALIAS"
            
            # If acronym explicitly
            if term_clean.isupper() and len(term_clean) > 1 and rel == "ALIAS":
                rel = "ACRONYM"
                
            return NormalizedSkill(
                raw_term=raw_term,
                canonical=node.canonical_name,
                skill_id=node.id,
                relationship=rel,
                confidence=1.0,
                version=version,
                is_negated=is_negated,
                evidence=evidence,
                source=source
            )
            
        return self._unknown(raw_term, is_negated, evidence, source)

    def _unknown(self, raw_term, is_negated, evidence, source):
        return NormalizedSkill(
            raw_term=raw_term,
            canonical=raw_term,
            skill_id="unknown",
            relationship="UNKNOWN",
            confidence=0.0,
            is_negated=is_negated,
            evidence=evidence,
            source=source
        )
        
    def _ambiguous(self, raw_term, candidates, is_negated, evidence, source):
        return NormalizedSkill(
            raw_term=raw_term,
            canonical=raw_term,
            skill_id="ambiguous",
            relationship="UNKNOWN",
            confidence=0.0,
            is_negated=is_negated,
            ambiguous=True,
            candidates=candidates,
            evidence=evidence,
            source=source
        )

    def compare_skills(self, resume_id: str, jd_id: str) -> MatchResult:
        if resume_id == jd_id and resume_id != "unknown" and resume_id != "ambiguous":
            return MatchResult(
                resume_term="", jd_term="",
                resume_skill_id=resume_id, jd_skill_id=jd_id,
                relationship="EXACT", confidence=1.0
            )
            
        res_node = self.nodes.get(resume_id)
        jd_node = self.nodes.get(jd_id)
        
        if not res_node or not jd_node:
            return MatchResult(
                resume_term="", jd_term="",
                resume_skill_id=resume_id, jd_skill_id=jd_id,
                relationship="UNKNOWN", confidence=0.0
            )
            
        # Check Resume -> JD relationships (Resume provides X, JD asks for Y)
        # e.g., Resume provides PostgreSQL (child of SQL). JD asks for SQL.
        for rel in res_node.relationships:
            if rel.target == jd_id:
                # If resume is a CHILD of JD, it's a strong match (Resume: PostgreSQL, JD: SQL)
                return MatchResult(
                    resume_term=res_node.canonical_name, jd_term=jd_node.canonical_name,
                    resume_skill_id=resume_id, jd_skill_id=jd_id,
                    relationship=rel.type, confidence=0.8
                )
                
        # Check JD -> Resume relationships (Resume provides X, JD asks for Y)
        # e.g., JD asks for PostgreSQL (child of SQL), Resume provides SQL.
        # This is weaker.
        for rel in jd_node.relationships:
            if rel.target == resume_id:
                return MatchResult(
                    resume_term=res_node.canonical_name, jd_term=jd_node.canonical_name,
                    resume_skill_id=resume_id, jd_skill_id=jd_id,
                    relationship=rel.type, confidence=0.5
                )

        return MatchResult(
            resume_term=res_node.canonical_name, jd_term=jd_node.canonical_name,
            resume_skill_id=resume_id, jd_skill_id=jd_id,
            relationship="UNKNOWN", confidence=0.0
        )

# Singleton instance
_engine = None

def get_engine() -> OntologyEngine:
    global _engine
    if _engine is None:
        _engine = OntologyEngine()
    return _engine
