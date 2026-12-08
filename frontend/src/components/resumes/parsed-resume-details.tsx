"use client";

import { useEffect, useState } from "react";
import {
  AlertCircle,
  Code2,
  Globe,
  Link2,
  Loader2,
  Mail,
  MapPin,
  Phone,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { ApiError, apiRequest } from "../../lib/api/client";

interface ExperienceItem {
  company: string | null;
  title: string | null;
  location: string | null;
  start_date: string | null;
  end_date: string | null;
  description: string | null;
}

interface EducationItem {
  institution: string | null;
  degree: string | null;
  field_of_study: string | null;
  start_date: string | null;
  end_date: string | null;
  description: string | null;
}

interface ProjectItem {
  name: string | null;
  description: string | null;
  technologies: string[];
}

interface ParsedResumeData {
  name: string | null;
  email: string | null;
  phone: string | null;
  location: string | null;
  linkedin: string | null;
  github: string | null;
  website: string | null;
  summary: string | null;
  skills: string[];
  experience: ExperienceItem[];
  education: EducationItem[];
  certifications: string[];
  languages: string[];
  projects: ProjectItem[];
}

interface ParsedResume {
  resume_id: string;
  status: string;
  parsed_data: ParsedResumeData | null;
  error: string | null;
  parsed_at: string | null;
  attempts: number;
}

function dateRange(start: string | null, end: string | null): string {
  return [start, end].filter(Boolean).join(" – ");
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h4 className="text-[11px] font-semibold tracking-wider text-slate-400 uppercase">{title}</h4>
      <div className="mt-2.5">{children}</div>
    </div>
  );
}

function ContactLine({ icon: Icon, value }: { icon: LucideIcon; value: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-slate-600">
      <Icon size={13} className="text-slate-400" aria-hidden="true" />
      {value}
    </span>
  );
}

export function ParsedResumeDetails({ resumeId }: { resumeId: string }) {
  const [data, setData] = useState<ParsedResume | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setError(null);
    apiRequest<ParsedResume>(`/api/v1/resumes/${resumeId}/parsed`, { method: "GET" })
      .then((result) => {
        if (!cancelled) setData(result);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : "Couldn't load parsed data.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [resumeId]);

  if (error) {
    return (
      <div className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-red-900">
        <AlertCircle size={16} className="mt-0.5 shrink-0 text-red-600" aria-hidden="true" />
        <p className="text-sm">{error}</p>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="flex items-center gap-2 text-sm text-slate-500">
        <Loader2 size={15} className="animate-spin" aria-hidden="true" />
        Loading parsed resume…
      </div>
    );
  }

  if (data.status === "PENDING" || data.status === "PROCESSING") {
    return (
      <div className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-sm text-amber-800">
        <Loader2 size={15} className="animate-spin" aria-hidden="true" />
        Still parsing this resume. It will appear here when ready.
      </div>
    );
  }

  if (data.status === "FAILED") {
    return (
      <div className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-red-900">
        <AlertCircle size={16} className="mt-0.5 shrink-0 text-red-600" aria-hidden="true" />
        <div>
          <p className="text-sm font-semibold">Parsing failed</p>
          <p className="mt-0.5 text-xs text-red-700">{data.error ?? "No details available."}</p>
        </div>
      </div>
    );
  }

  const parsed = data.parsed_data;
  if (!parsed) {
    return (
      <p className="rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-500">
        No structured data was extracted from this resume.
      </p>
    );
  }

  const contacts = [
    { icon: Mail, value: parsed.email },
    { icon: Phone, value: parsed.phone },
    { icon: MapPin, value: parsed.location },
    { icon: Link2, value: parsed.linkedin },
    { icon: Code2, value: parsed.github },
    { icon: Globe, value: parsed.website },
  ].filter((c): c is { icon: LucideIcon; value: string } => Boolean(c.value));

  return (
    <div className="flex flex-col gap-5">
      <div>
        <p className="text-base font-semibold tracking-tight text-slate-950">
          {parsed.name ?? "Parsed resume"}
        </p>
        {contacts.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1.5">
            {contacts.map((contact) => (
              <ContactLine key={contact.value} icon={contact.icon} value={contact.value} />
            ))}
          </div>
        )}
      </div>

      {parsed.summary && (
        <Section title="Summary">
          <p className="text-sm leading-relaxed whitespace-pre-line text-slate-600">
            {parsed.summary}
          </p>
        </Section>
      )}

      {parsed.skills.length > 0 && (
        <Section title="Skills">
          <div className="flex flex-wrap gap-1.5">
            {parsed.skills.map((skill) => (
              <span
                key={skill}
                className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-xs text-slate-700"
              >
                {skill}
              </span>
            ))}
          </div>
        </Section>
      )}

      {parsed.experience.length > 0 && (
        <Section title="Experience">
          <ul className="flex flex-col gap-4">
            {parsed.experience.map((exp, index) => (
              <li key={index}>
                <p className="text-sm font-semibold text-slate-900">
                  {exp.title ?? "Role"}
                  {exp.company ? ` · ${exp.company}` : ""}
                </p>
                <p className="mt-0.5 text-xs text-slate-500">
                  {[exp.location, dateRange(exp.start_date, exp.end_date)]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
                {exp.description && (
                  <p className="mt-1 text-sm leading-relaxed whitespace-pre-line text-slate-600">
                    {exp.description}
                  </p>
                )}
              </li>
            ))}
          </ul>
        </Section>
      )}

      {parsed.education.length > 0 && (
        <Section title="Education">
          <ul className="flex flex-col gap-3">
            {parsed.education.map((edu, index) => (
              <li key={index}>
                <p className="text-sm font-semibold text-slate-900">
                  {edu.institution ?? "Institution"}
                </p>
                <p className="mt-0.5 text-xs text-slate-500">
                  {[edu.degree, edu.field_of_study, dateRange(edu.start_date, edu.end_date)]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {parsed.projects.length > 0 && (
        <Section title="Projects">
          <ul className="flex flex-col gap-3">
            {parsed.projects.map((project, index) => (
              <li key={index}>
                <p className="text-sm font-semibold text-slate-900">{project.name ?? "Project"}</p>
                {project.description && (
                  <p className="mt-0.5 text-sm leading-relaxed text-slate-600">
                    {project.description}
                  </p>
                )}
                {project.technologies.length > 0 && (
                  <p className="mt-1 font-mono text-[11px] text-slate-500">
                    {project.technologies.join(" · ")}
                  </p>
                )}
              </li>
            ))}
          </ul>
        </Section>
      )}

      {parsed.certifications.length > 0 && (
        <Section title="Certifications">
          <p className="text-sm text-slate-600">{parsed.certifications.join(" · ")}</p>
        </Section>
      )}

      {parsed.languages.length > 0 && (
        <Section title="Languages">
          <p className="text-sm text-slate-600">{parsed.languages.join(" · ")}</p>
        </Section>
      )}
    </div>
  );
}
