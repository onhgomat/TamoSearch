
import pytest

from crawler.hatc.algorithms.eaar.coverage import (
    EvidenceCoverageAnalyzer,
    QueryAspect,
    QueryPlan,
)


@pytest.fixture
def analyzer():
    return EvidenceCoverageAnalyzer()


def test_full_coverage(analyzer):
    plan = QueryPlan(
        aspects=(
            QueryAspect(
                name="database",
                terms=("mongodb", "mysql"),
            ),
            QueryAspect(
                name="performance",
                terms=("performance", "speed"),
            ),
        )
    )

    report = analyzer.analyze(
        plan,
        [
            "MongoDB performance and speed",
            "MySQL database performance",
        ],
    )

    assert report.overall_coverage == 1.0
    assert report.evidence_deficit == 0.0
    assert report.missing_aspects == ()


def test_partial_coverage(analyzer):
    plan = QueryPlan(
        aspects=(
            QueryAspect(
                name="database comparison",
                terms=("mongodb", "mysql"),
            ),
        )
    )

    report = analyzer.analyze(
        plan,
        ["MongoDB is a document database"],
    )

    result = report.aspect_results[0]

    assert result.matched_terms == ("mongodb",)
    assert result.missing_terms == ("mysql",)
    assert result.coverage_score == 0.5
    assert report.overall_coverage == 0.5
    assert report.evidence_deficit == 0.5
    assert report.missing_aspects == ("database comparison",)


def test_zero_coverage(analyzer):
    plan = QueryPlan(
        aspects=(
            QueryAspect(
                name="database",
                terms=("mongodb", "mysql"),
            ),
        )
    )

    report = analyzer.analyze(plan, ["Python programming"])

    assert report.overall_coverage == 0.0
    assert report.evidence_deficit == 1.0


def test_weighted_coverage(analyzer):
    plan = QueryPlan(
        aspects=(
            QueryAspect(
                name="important",
                terms=("mongodb",),
                weight=3.0,
            ),
            QueryAspect(
                name="secondary",
                terms=("python",),
                weight=1.0,
            ),
        )
    )

    report = analyzer.analyze(
        plan,
        ["MongoDB database"],
    )

    assert report.overall_coverage == 0.75
    assert report.evidence_deficit == 0.25


def test_supporting_document_indices(analyzer):
    plan = QueryPlan(
        aspects=(
            QueryAspect(
                name="database",
                terms=("mongodb", "mysql"),
            ),
        )
    )

    report = analyzer.analyze(
        plan,
        [
            "MongoDB database",
            "Python programming",
            "MySQL database",
        ],
    )

    result = report.aspect_results[0]

    assert result.supporting_document_indices == (0, 2)


def test_matching_is_case_insensitive(analyzer):
    plan = QueryPlan(
        aspects=(
            QueryAspect(
                name="database",
                terms=("mongodb",),
            ),
        )
    )

    report = analyzer.analyze(plan, ["MONGODB DATABASE"])

    assert report.overall_coverage == 1.0


def test_matching_uses_token_boundaries(analyzer):
    plan = QueryPlan(
        aspects=(
            QueryAspect(
                name="database",
                terms=("sql",),
            ),
        )
    )

    report = analyzer.analyze(plan, ["NoSQL database"])

    assert report.overall_coverage == 0.0


def test_unicode_normalization(analyzer):
    plan = QueryPlan(
        aspects=(
            QueryAspect(
                name="technology",
                terms=("café",),
            ),
        )
    )

    report = analyzer.analyze(plan, ["CAFÉ"])

    assert report.overall_coverage == 1.0


def test_empty_document_collection(analyzer):
    plan = QueryPlan(
        aspects=(
            QueryAspect(
                name="database",
                terms=("mongodb",),
            ),
        )
    )

    report = analyzer.analyze(plan, [])

    assert report.overall_coverage == 0.0
    assert report.evidence_deficit == 1.0


def test_empty_document_is_allowed(analyzer):
    plan = QueryPlan(
        aspects=(
            QueryAspect(
                name="database",
                terms=("mongodb",),
            ),
        )
    )

    report = analyzer.analyze(plan, [""])

    assert report.overall_coverage == 0.0


def test_rejects_empty_aspect_name():
    with pytest.raises(ValueError):
        QueryAspect(name="", terms=("mongodb",))


def test_rejects_empty_aspect_terms():
    with pytest.raises(ValueError):
        QueryAspect(name="database", terms=())


def test_rejects_multiword_term():
    with pytest.raises(ValueError):
        QueryAspect(
            name="database",
            terms=("mongo db",),
        )


def test_rejects_duplicate_terms():
    with pytest.raises(ValueError):
        QueryAspect(
            name="database",
            terms=("MongoDB", "mongodb"),
        )


def test_rejects_invalid_weight():
    with pytest.raises(ValueError):
        QueryAspect(
            name="database",
            terms=("mongodb",),
            weight=0,
        )


def test_rejects_duplicate_aspect_names():
    with pytest.raises(ValueError):
        QueryPlan(
            aspects=(
                QueryAspect("database", ("mongodb",)),
                QueryAspect("DATABASE", ("mysql",)),
            )
        )


def test_rejects_invalid_query_plan(analyzer):
    with pytest.raises(TypeError):
        analyzer.analyze("database", ["MongoDB"])


def test_rejects_string_instead_of_document_collection(analyzer):
    plan = QueryPlan(
        aspects=(QueryAspect("database", ("mongodb",)),)
    )

    with pytest.raises(TypeError):
        analyzer.analyze(plan, "MongoDB database")


def test_rejects_non_string_document(analyzer):
    plan = QueryPlan(
        aspects=(QueryAspect("database", ("mongodb",)),)
    )

    with pytest.raises(TypeError):
        analyzer.analyze(plan, ["MongoDB", 123])
