
import pytest

from crawler.hatc.algorithms.eaar.decomposer import (
    QueryAspectDecomposer,
)


@pytest.fixture
def decomposer():
    return QueryAspectDecomposer()


def test_detects_comparison_intent(decomposer):
    result = decomposer.decompose(
        "Compare MongoDB and MySQL performance"
    )

    assert result.intent == "comparison"


def test_detects_definition_intent(decomposer):
    result = decomposer.decompose("What is Python?")

    assert result.intent == "definition"


def test_detects_explanation_intent(decomposer):
    result = decomposer.decompose(
        "Why is Python popular?"
    )

    assert result.intent == "explanation"


def test_detects_instruction_intent(decomposer):
    result = decomposer.decompose(
        "How to build a search engine"
    )

    assert result.intent == "instruction"


def test_detects_general_intent(decomposer):
    result = decomposer.decompose(
        "Python programming language"
    )

    assert result.intent == "general"


def test_extracts_known_entities(decomposer):
    result = decomposer.decompose(
        "MongoDB vs MySQL"
    )

    assert result.entities == ("mongodb", "mysql")


def test_extracts_multiword_entity(decomposer):
    result = decomposer.decompose(
        "Machine learning applications"
    )

    assert "machine learning" in result.entities


def test_extracts_performance_attribute(decomposer):
    result = decomposer.decompose(
        "MongoDB performance"
    )

    assert any(
        aspect.name == "performance"
        for aspect in result.aspects.aspects
    )


def test_extracts_security_attribute(decomposer):
    result = decomposer.decompose(
        "Python security"
    )

    assert any(
        aspect.name == "security"
        for aspect in result.aspects.aspects
    )


def test_extracts_context(decomposer):
    result = decomposer.decompose(
        "MongoDB for small applications"
    )

    context = next(
        aspect
        for aspect in result.aspects.aspects
        if aspect.name == "context"
    )

    assert "small" in context.terms
    assert "applications" in context.terms


def test_extracts_general_concepts(decomposer):
    result = decomposer.decompose(
        "Python programming tutorial"
    )

    general = next(
        aspect
        for aspect in result.aspects.aspects
        if aspect.name == "general concepts"
    )

    assert "programming" in general.terms
    assert "tutorial" in general.terms


def test_preserves_original_query(decomposer):
    query = "MongoDB performance"

    result = decomposer.decompose(query)

    assert result.original_query == query


def test_normalizes_query(decomposer):
    result = decomposer.decompose("  MONGODB PERFORMANCE  ")

    assert result.normalized_query == "mongodb performance"


def test_custom_entity_vocabulary():
    decomposer = QueryAspectDecomposer(
        entity_vocabulary=("redis", "elasticsearch")
    )

    result = decomposer.decompose(
        "Redis versus Elasticsearch"
    )

    assert result.entities == ("elasticsearch", "redis")


def test_does_not_match_partial_entity_names(decomposer):
    result = decomposer.decompose("mysqlish applications")

    assert "mysql" not in result.entities


def test_rejects_empty_query(decomposer):
    with pytest.raises(ValueError):
        decomposer.decompose("   ")


def test_rejects_non_string_query(decomposer):
    with pytest.raises(TypeError):
        decomposer.decompose(123)


def test_rejects_invalid_entity_vocabulary():
    with pytest.raises(TypeError):
        QueryAspectDecomposer(entity_vocabulary="mongodb")


def test_rejects_invalid_entity_item():
    with pytest.raises(TypeError):
        QueryAspectDecomposer(
            entity_vocabulary=("mongodb", 123)
        )


def test_rejects_empty_entity():
    with pytest.raises(ValueError):
        QueryAspectDecomposer(entity_vocabulary=("",))


def test_result_contains_valid_query_plan(decomposer):
    result = decomposer.decompose(
        "Compare MongoDB and MySQL performance"
    )

    assert len(result.aspects.aspects) > 0
