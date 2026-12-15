
"""Manually curated multi-domain TamoSearch benchmark queries.

This file contains evaluation queries only.
It does not influence crawling, retrieval, or ranking.
"""

BENCHMARK_QUERIES = {
    "programming": [
        "Java memory management",
        "C++ pointers and references",
        "JavaScript asynchronous promises",
    ],
    "machine_learning": [
        "Transformer neural network architecture",
        "Convolutional neural networks for image classification",
        "Gradient descent optimization",
    ],
    "data_science": [
        "Data normalization techniques",
        "Statistical hypothesis testing",
        "Data visualization methods",
    ],
    "databases": [
        "SQL joins and relational databases",
        "MongoDB indexing strategies",
        "Database transaction properties",
    ],
    "operating_systems": [
        "Operating system process scheduling",
        "Virtual memory management",
        "Deadlock prevention and avoidance",
    ],
    "computer_networks": [
        "TCP versus UDP protocols",
        "Domain name system resolution",
        "HTTP protocol request and response",
    ],
    "mathematics": [
        "Eigenvalues and eigenvectors",
        "Differential equations applications",
        "Probability distributions",
    ],
    "physics": [
        "Electromagnetic induction",
        "Fundamentals of quantum mechanics",
        "Newton laws of motion",
    ],
    "chemistry": [
        "Periodic table trends",
        "Chemical bonding types",
        "Chemical reaction kinetics",
    ],
    "biology": [
        "DNA replication process",
        "Cellular respiration",
        "Natural selection and evolution",
    ],
    "economics": [
        "Causes and effects of inflation",
        "Supply and demand economics",
        "Monetary policy and interest rates",
    ],
    "geography_history": [
        "Plate tectonics and continental drift",
        "Causes of the industrial revolution",
        "Global climate zones",
    ],
}


def get_all_queries() -> list[str]:
    """Return all benchmark queries in a stable order."""

    return [
        query
        for queries in BENCHMARK_QUERIES.values()
        for query in queries
    ]


def get_query_count() -> int:
    """Return the total number of benchmark queries."""

    return sum(
        len(queries)
        for queries in BENCHMARK_QUERIES.values()
    )
