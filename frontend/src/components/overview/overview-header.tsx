import Link from "next/link";
import { Upload } from "lucide-react";

export function OverviewHeader({ name, showUpload }: { name?: string; showUpload: boolean }) {
  return (
    <header className="flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
      <div>
        <h1 className="editorial-heading">Welcome{name ? `, ${name}` : ""}</h1>
        <p className="mt-3 max-w-xl text-muted">
          Northline parses your resume, then continuously searches verified job sources for roles
          that match your experience.
        </p>
      </div>
      {showUpload && (
        <Link
          href="/resumes"
          className="inline-flex shrink-0 items-center gap-2 bg-primary px-4 py-2.5 text-sm font-medium text-on-primary transition-colors hover:bg-secondary"
        >
          <Upload size={15} aria-hidden="true" />
          Upload another resume
        </Link>
      )}
    </header>
  );
}
