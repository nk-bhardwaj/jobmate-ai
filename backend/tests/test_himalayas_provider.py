import httpx
import pytest

from app.modules.jobs.providers.base import JobProviderError
from app.modules.jobs.providers.himalayas import HimalayasProvider
from app.modules.jobs.schemas import EmploymentType, SalaryPeriod


def _job_record(**overrides):
    record = {
        "guid": "https://himalayas.app/companies/acme/jobs/backend-engineer",
        "title": "Backend Engineer",
        "companyName": "Acme Corp",
        "companySlug": "acme-corp",
        "employmentType": "Full Time",
        "minSalary": 60000,
        "maxSalary": 80000,
        "salaryPeriod": "annual",
        "currency": "USD",
        "locationRestrictions": ["India"],
        "pubDate": 1764000000,
        "applicationLink": "https://himalayas.app/companies/acme/jobs/backend-engineer?utm_source=api",
        "description": "<p>Build APIs</p><ul><li>Python</li><li>FastAPI</li></ul>",
        "categories": ["Software-Engineer"],
    }
    record.update(overrides)
    return record


def _api_payload(jobs, total_count, offset=0):
    return {
        "comments": "Search results come 20 to a page. Pass ?page=2 for more.",
        "offset": offset,
        "limit": 20,
        "totalCount": total_count,
        "jobs": jobs,
    }


def _provider(handler, **client_kwargs):
    transport = httpx.MockTransport(handler)
    return HimalayasProvider(client=httpx.Client(transport=transport), **client_kwargs)


def test_search_maps_fields_to_normalized_job():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = request
        return httpx.Response(200, json=_api_payload([_job_record()], total_count=1))

    provider = _provider(handler)
    page = provider.search_jobs("python developer", country="IN", sort="recent")

    assert len(page.jobs) == 1
    job = page.jobs[0]
    assert job.provider == "himalayas"
    assert job.external_id == "https://himalayas.app/companies/acme/jobs/backend-engineer"
    assert job.title == "Backend Engineer"
    assert job.company == "Acme Corp"
    assert job.location == "India"
    assert job.employment_type is EmploymentType.FULL_TIME
    assert job.salary_min == 60000
    assert job.salary_max == 80000
    assert job.currency == "USD"
    assert job.salary_period is SalaryPeriod.YEAR
    assert (
        job.application_url
        == "https://himalayas.app/companies/acme/jobs/backend-engineer?utm_source=api"
    )
    assert job.posted_at is not None and job.posted_at.year == 2025
    assert "Python" in (job.description or "")
    assert job.raw["companySlug"] == "acme-corp"
    assert page.total_count == 1
    assert page.has_more is False

    assert captured["url"].url.path == "/jobs/api/search"
    assert captured["url"].url.params["q"] == "python developer"
    assert captured["url"].url.params["page"] == "1"
    assert captured["url"].url.params["country"] == "IN"
    assert captured["url"].url.params["sort"] == "recent"


def test_search_only_sends_documented_params():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = request
        return httpx.Response(200, json=_api_payload([], total_count=0))

    provider = _provider(handler)
    provider.search_jobs("python")

    assert set(captured["url"].url.params) == {"q", "page"}


def test_search_strips_html_and_decodes_entities_in_description():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_api_payload(
                [_job_record(description="<p>Role: API &amp; data<br><strong>Remote</strong></p>")],
                total_count=1,
            ),
        )

    page = _provider(handler).search_jobs("python")
    assert page.jobs[0].description == "Role: API & data\nRemote"


def test_search_pagination_has_more():
    def handler(request: httpx.Request) -> httpx.Response:
        offset = int(request.url.params.get("page", "1")) - 1
        count = 20 if offset == 0 else 5
        return httpx.Response(
            200, json=_api_payload([_job_record()] * count, total_count=45, offset=offset * 20)
        )

    provider = _provider(handler)
    first = provider.search_jobs("python", page=1)
    last = provider.search_jobs("python", page=3)

    assert first.has_more is True
    assert last.has_more is False
    assert first.total_count == 45


def test_search_skips_malformed_records():
    records = [
        _job_record(),
        _job_record(title=""),  # no title
        _job_record(guid=None, applicationLink=None),  # no dedup key
        _job_record(applicationLink=None),  # no apply link
        "not-a-dict",
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_api_payload(records, total_count=len(records)))

    page = _provider(handler).search_jobs("python")

    assert len(page.jobs) == 1
    assert page.jobs[0].title == "Backend Engineer"


def test_search_skips_record_that_fails_schema_validation():
    # A title over NormalizedJob's 500-char cap must skip only that record.
    records = [
        _job_record(),
        _job_record(guid="https://himalayas.app/companies/acme/jobs/x", title="x" * 501),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_api_payload(records, total_count=len(records)))

    page = _provider(handler).search_jobs("python")

    assert len(page.jobs) == 1
    assert page.jobs[0].title == "Backend Engineer"


def test_search_falls_back_to_application_link_as_external_id():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_api_payload([_job_record(guid=None)], total_count=1))

    page = _provider(handler).search_jobs("python")

    assert (
        page.jobs[0].external_id
        == "https://himalayas.app/companies/acme/jobs/backend-engineer?utm_source=api"
    )


def test_search_maps_unknown_employment_type_to_other():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json=_api_payload([_job_record(employmentType="Volunteer")], total_count=1)
        )

    page = _provider(handler).search_jobs("python")

    assert page.jobs[0].employment_type is EmploymentType.OTHER


def test_search_caps_long_location_restrictions():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_api_payload(
                [
                    _job_record(
                        locationRestrictions=[
                            "Albania",
                            "Algeria",
                            "Angola",
                            "Argentina",
                            "Armenia",
                            "Australia",
                            "Austria",
                        ]
                    )
                ],
                total_count=1,
            ),
        )

    page = _provider(handler).search_jobs("python")
    job = page.jobs[0]

    assert job.location == "Albania, Algeria, Angola, Argentina, Armenia (+2 more)"
    assert job.raw["locationRestrictions"][6] == "Austria"


def test_search_drops_salary_without_valid_period():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_api_payload(
                [_job_record(minSalary=50, salaryPeriod=None, currency=None)], total_count=1
            ),
        )

    page = _provider(handler).search_jobs("python")
    job = page.jobs[0]

    assert job.salary_min is None
    assert job.salary_max is None
    assert job.salary_period is None
    assert job.raw["minSalary"] == 50  # original data preserved


def test_search_invalid_page_raises():
    provider = _provider(lambda request: httpx.Response(200, json=_api_payload([], 0)))

    with pytest.raises(JobProviderError, match="page must be >= 1"):
        provider.search_jobs("python", page=0)


def test_search_http_error_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="server error")

    provider = _provider(handler)

    with pytest.raises(JobProviderError, match="HTTP 500"):
        provider.search_jobs("python")


def test_search_timeout_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    provider = _provider(handler)

    with pytest.raises(JobProviderError, match="request failed"):
        provider.search_jobs("python")


def test_search_unprocessable_response_raises():
    for payload in ({"jobs": "nope"}, "not-a-dict", {"noJobs": []}):

        def handler(request: httpx.Request, _payload: object = payload) -> httpx.Response:
            return httpx.Response(200, json=_payload)

        provider = _provider(handler)

        with pytest.raises(JobProviderError, match="unprocessable"):
            provider.search_jobs("python")
