import httpx
import pytest

from app.modules.jobs.providers.base import JobProviderError
from app.modules.jobs.providers.jobicy import JobicyProvider
from app.modules.jobs.schemas import EmploymentType, SalaryPeriod


def _job_record(**overrides):
    record = {
        "id": 167871,
        "url": "https://jobicy.com/jobs/167871-principal-ai-solutions-architect",
        "jobTitle": "Principal AI Solutions Architect",
        "companyName": "Neo4j",
        "companySlug": "neo4j",
        "jobIndustry": ["Software Engineering"],
        "jobType": ["Full-Time"],
        "jobTypeSlugs": ["full-time"],
        "jobGeo": "USA",
        "jobLevel": "Senior",
        "jobLevelSlugs": ["senior"],
        "jobExcerpt": "About Neo4j: graph intelligence platform.",
        "jobDescription": "<p>About <strong>Neo4j</strong></p><ul><li>Graphs</li></ul>",
        "pubDate": "2026-12-07T11:18:44+00:00",
        "expiryDate": "2027-01-06T23:59:59+00:00",
        "salaryMin": 220000,
        "salaryMax": 310000,
        "salaryCurrency": "USD",
        "salaryPeriod": "yearly",
    }
    record.update(overrides)
    return record


def _api_payload(jobs, next_cursor=None, has_more=None):
    return {
        "jobs": jobs,
        "jobCount": len(jobs),
        "nextCursor": next_cursor,
        "hasMore": has_more if has_more is not None else next_cursor is not None,
        "lastUpdate": "2026-12-07T11:18:44+00:00",
        "apiVersion": "2.4.1",
        "success": True,
        "statusCode": 200,
    }


def _provider(handler, **client_kwargs):
    transport = httpx.MockTransport(handler)
    return JobicyProvider(client=httpx.Client(transport=transport), **client_kwargs)


def test_search_maps_fields_to_normalized_job():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = request
        return httpx.Response(200, json=_api_payload([_job_record()]))

    page = _provider(handler).search_jobs("python developer", count=5)

    assert len(page.jobs) == 1
    job = page.jobs[0]
    assert job.provider == "jobicy"
    assert job.external_id == "167871"
    assert job.title == "Principal AI Solutions Architect"
    assert job.company == "Neo4j"
    assert job.location == "USA"
    assert job.employment_type is EmploymentType.FULL_TIME
    assert job.salary_min == 220000
    assert job.salary_max == 310000
    assert job.currency == "USD"
    assert job.salary_period is SalaryPeriod.YEAR
    # The Jobicy listing URL is the application link for public requests.
    assert job.application_url == "https://jobicy.com/jobs/167871-principal-ai-solutions-architect"
    assert job.posted_at is not None and job.posted_at.year == 2026
    assert "Graphs" in (job.description or "")
    assert job.raw["companySlug"] == "neo4j"
    assert page.total_count is None
    assert page.has_more is False
    assert page.next_cursor is None

    assert captured["url"].url.path == "/api/jobs"
    assert captured["url"].url.params["tag"] == "python developer"
    assert captured["url"].url.params["count"] == "5"
    assert "page" not in captured["url"].url.params


def test_search_only_sends_documented_params():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = request
        return httpx.Response(200, json=_api_payload([]))

    provider = _provider(handler)
    provider.search_jobs(
        "python", cursor="opaque-token", geo="usa", industry="engineering", order="newest"
    )

    assert set(captured["url"].url.params) == {
        "tag",
        "cursor",
        "geo",
        "industry",
        "order",
    }
    assert captured["url"].url.params["cursor"] == "opaque-token"


def test_search_returns_cursor_pagination_info():
    def handler(request: httpx.Request) -> httpx.Response:
        if "cursor" in request.url.params:
            return httpx.Response(200, json=_api_payload([_job_record(id=2)], next_cursor=None))
        return httpx.Response(200, json=_api_payload([_job_record(id=1)], next_cursor="opaque"))

    provider = _provider(handler)
    first = provider.search_jobs("python")
    last = provider.search_jobs("python", cursor=first.next_cursor)

    assert first.has_more is True
    assert first.next_cursor == "opaque"
    assert last.has_more is False
    assert last.next_cursor is None
    assert last.jobs[0].external_id == "2"


def test_search_skips_malformed_records():
    records = [
        _job_record(),
        _job_record(id=None),  # no stable ID
        _job_record(id="not-a-number"),
        _job_record(jobTitle=""),  # no title
        _job_record(url=None),  # no listing URL
        "not-a-dict",
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_api_payload(records))

    page = _provider(handler).search_jobs("python")

    assert len(page.jobs) == 1
    assert page.jobs[0].external_id == "167871"


def test_search_skips_record_that_fails_schema_validation():
    # A title over NormalizedJob's 500-char cap must skip only that record.
    records = [
        _job_record(),
        _job_record(id=2, jobTitle="x" * 501),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_api_payload(records))

    page = _provider(handler).search_jobs("python")

    assert len(page.jobs) == 1
    assert page.jobs[0].external_id == "167871"


def test_search_falls_back_to_display_job_type_when_slugs_missing():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_api_payload([_job_record(jobTypeSlugs=None, jobType=["Part Time"])]),
        )

    page = _provider(handler).search_jobs("python")

    assert page.jobs[0].employment_type is EmploymentType.PART_TIME


def test_search_falls_back_to_excerpt_when_description_missing():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_api_payload([_job_record(jobDescription=None)]))

    page = _provider(handler).search_jobs("python")

    assert page.jobs[0].description == "About Neo4j: graph intelligence platform."


def test_search_drops_salary_without_valid_period():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_api_payload(
                [_job_record(salaryMin=100, salaryMax=None, salaryPeriod=None, salaryCurrency=None)]
            ),
        )

    page = _provider(handler).search_jobs("python")
    job = page.jobs[0]

    assert job.salary_min is None
    assert job.salary_max is None
    assert job.salary_period is None
    assert job.raw["salaryMin"] == 100  # original data preserved


def test_search_strips_html_and_decodes_entities_in_description():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_api_payload(
                [
                    _job_record(
                        jobDescription="<p>Role: API &amp; data<br><strong>Remote</strong></p>"
                    )
                ]
            ),
        )

    page = _provider(handler).search_jobs("python")

    assert page.jobs[0].description == "Role: API & data\nRemote"


def test_search_rejects_tag_that_is_too_short():
    provider = _provider(lambda request: httpx.Response(200, json=_api_payload([])))

    with pytest.raises(JobProviderError, match="at least 2 characters"):
        provider.search_jobs("p")


def test_search_rejects_tag_that_is_too_long():
    provider = _provider(lambda request: httpx.Response(200, json=_api_payload([])))

    with pytest.raises(JobProviderError, match="at most 140 characters"):
        provider.search_jobs("x" * 141)


def test_search_rejects_invalid_count():
    provider = _provider(lambda request: httpx.Response(200, json=_api_payload([])))

    with pytest.raises(JobProviderError, match="between 1 and 100"):
        provider.search_jobs("python", count=101)


def test_search_http_error_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="server error")

    with pytest.raises(JobProviderError, match="HTTP 500"):
        _provider(handler).search_jobs("python")


def test_search_rate_limit_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "5"})

    with pytest.raises(JobProviderError, match="HTTP 429"):
        _provider(handler).search_jobs("python")


def test_search_timeout_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    with pytest.raises(JobProviderError, match="request failed"):
        _provider(handler).search_jobs("python")


def test_search_error_envelope_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "success": False,
                "statusCode": 400,
                "error": "Invalid tag syntax",
                "jobs": [],
            },
        )

    with pytest.raises(JobProviderError, match="unprocessable"):
        _provider(handler).search_jobs("python")


def test_search_unprocessable_response_raises():
    for payload in ({"jobs": "nope"}, "not-a-dict", {"noJobs": []}):

        def handler(request: httpx.Request, _payload: object = payload) -> httpx.Response:
            return httpx.Response(200, json=_payload)

        with pytest.raises(JobProviderError, match="unprocessable"):
            _provider(handler).search_jobs("python")
