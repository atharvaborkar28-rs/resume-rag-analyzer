from utils import rag


class Doc:
    def __init__(self, text):
        self.page_content = text


class Store:
    def __init__(self, docs=None, fail=False):
        self.docs, self.fail, self.last_kwargs = docs or [], fail, None

    def similarity_search(self, query, **kwargs):
        self.last_kwargs = kwargs
        if self.fail:
            raise RuntimeError("index broken")
        return self.docs


class Resp:
    text = "He knows SQL."


class OkModel:
    def __init__(self, *a, **k):
        pass

    def generate_content(self, *a, **k):
        return Resp()


class BrokenModel(OkModel):
    def generate_content(self, *a, **k):
        raise RuntimeError("rate limit")


def test_returns_answer_and_sources(monkeypatch):
    monkeypatch.setattr(rag.genai, "GenerativeModel", OkModel)
    store = Store([Doc("SQL for 2 years"), Doc("Power BI dashboards")])
    answer, sources = rag.answer_question_with_sources("Does he know SQL?", store)
    assert answer == "He knows SQL."
    assert sources == ["SQL for 2 years", "Power BI dashboards"]


def test_no_passages_means_not_found_and_no_sources(monkeypatch):
    monkeypatch.setattr(rag.genai, "GenerativeModel", OkModel)
    answer, sources = rag.answer_question_with_sources("anything", Store([]))
    assert answer == rag.NOT_FOUND and sources == []


def test_search_failure_is_reported_not_raised():
    answer, sources = rag.answer_question_with_sources("q", Store(fail=True))
    assert answer.startswith("⚠️") and sources == []


def test_ai_failure_gives_no_sources(monkeypatch):
    monkeypatch.setattr(rag.genai, "GenerativeModel", BrokenModel)
    answer, sources = rag.answer_question_with_sources("q", Store([Doc("x")]))
    assert answer.startswith("⚠️") and sources == []


def test_answer_question_still_returns_text(monkeypatch):
    monkeypatch.setattr(rag.genai, "GenerativeModel", OkModel)
    assert rag.answer_question("q", Store([Doc("x")])) == "He knows SQL."


def test_candidate_filter_is_passed_to_the_store(monkeypatch):
    monkeypatch.setattr(rag.genai, "GenerativeModel", OkModel)
    store = Store([Doc("x")])
    rag.answer_question_with_sources("q", store, candidate_id="priya", k=2)
    assert store.last_kwargs == {"k": 2, "filter": {"candidate": "priya"}}
