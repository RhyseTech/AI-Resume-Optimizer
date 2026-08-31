import time
from ai_resume_ontology import get_engine

FIXTURES = [
    "AWS",
    "Amazon Web Services",
    "Amazon",
    "GCP",
    "Azure",
    "C#",
    "C++",
    "C Sharp",
    ".NET",
    "DotNet",
    "Python",
    "Python 3.11",
    "SQL",
    "PostgreSQL",
    "Postgres",
    "PySpark",
    "Spark",
    "Apache Spark",
    "Databricks",
    "Docker",
    "Kubernetes",
    "React",
    "React Native",
    "JavaScript",
    "Spring",
    "Spring 2024",
    "Go",
    "Go to production",
    "R",
    "Senior",
    "CI/CD",
    "GitHub Actions",
    "ASP.NET"
]

def main():
    print("--- Ontology Normalization Diagnostic ---")
    engine = get_engine()
    
    print(f"{'Raw Term':<25} | {'Canonical':<20} | {'Type':<12} | {'Relationship':<12} | {'Version':<7} | {'Time (ms)':<9}")
    print("-" * 100)
    
    total_time = 0
    for term in FIXTURES:
        start = time.perf_counter()
        
        # We simulate contextual guards
        ctx = None
        if term == "Go to production":
            raw = "Go"
            ctx = "Go to production"
        elif term == "Senior":
            raw = "R"
            ctx = "Senior"
        else:
            raw = term
            
        res = engine.normalize_term(raw, context=ctx)
        
        elapsed = (time.perf_counter() - start) * 1000
        total_time += elapsed
        
        ver = res.version if res.version else "-"
        
        node = engine.nodes.get(res.skill_id)
        node_type = node.category if node else "unknown"
        
        print(f"{raw:<25} | {res.canonical:<20} | {node_type:<12} | {res.relationship:<12} | {ver:<7} | {elapsed:.3f}")
        
    print("-" * 100)
    print(f"Total time for {len(FIXTURES)} terms: {total_time:.3f} ms")
    
    print("\n--- Relationship Comparisons ---")
    comparisons = [
        ("postgresql", "sql"),
        ("aws", "azure"),
        ("react", "javascript"),
        ("aws", "gcp"),
        ("python", "pyspark"),
        ("databricks", "apache_spark"),
        ("c_sharp", "dotnet")
    ]
    
    for a, b in comparisons:
        res = engine.compare_skills(a, b)
        print(f"{engine.nodes[a].canonical_name:<15} vs {engine.nodes[b].canonical_name:<15} -> {res.relationship} (Confidence: {res.confidence})")

if __name__ == "__main__":
    main()
