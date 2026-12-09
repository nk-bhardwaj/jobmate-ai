// Job descriptions arrive as plain text: providers strip HTML, so bullet
// markers and section structure are lost. Everything below is heuristic.
const HEADING_RE =
  /^(?:(?:our|the|your|key|main|core)\s+)?(description|about|overview|summary|responsibilit|duties|requirements?|qualifications?|skills?|experience|education|benefits?|perks|location|hours|salary|compensation|equipment|training|challenges?|ways of working|what you|who you|we offer|role)\b/i;
const META_RE = /^([A-Za-z][A-Za-z /&'().-]{1,40}):\s*(.+)$/;
const BULLET_RE = /^(?:[-–—•·*]|\d{1,2}[.)])\s+(.+)/;

const SENTENCE_END_RE = /[.!?]$/;
const CONTENT_LINE_RE = /[.!?]$/;
const DANGLING_END_RE = /\b(a|an|the|and|or|for|to|of|with|in|on|at|by|from|as|our|your|their|its|this|that|these|those)$/i;
const LIST_SECTION_RE =
  /(skills?|fit|challenges?|responsibilit|duties|requirements?|qualifications?|bonus|benefits?|perks|what you|offer)/i;

type Block =
  | { type: "heading"; text: string }
  | { type: "paragraph"; text: string }
  | { type: "meta"; label: string; value: string }
  | { type: "list"; items: string[] };

/** A short line with no sentence punctuation that introduces a content line. */
function isHeading(line: string, next: string | null): boolean {
  if (line.length > 80) return false;
  if (SENTENCE_END_RE.test(line)) return false;
  if (line.endsWith(":")) return true;
  // Keyword headings only when the line is short, so list items that merely
  // start with a keyword ("Experience working with BI tools...") stay prose.
  if (HEADING_RE.test(line) && line.split(/\s+/).length <= 6) return true;
  // All-caps labels such as "REQUIRED SKILLS"
  if (/[A-Z]{3}/.test(line) && line === line.toUpperCase()) return true;
  // Sentence-case headings: "Challenges that await you", "Innovative Spirit".
  // Only when a real content line follows, so wrapped fragments stay paragraphs.
  const words = line.split(/\s+/);
  if (words.length < 2 || words.length > 7) return false;
  if (line.includes(",")) return false;
  if (DANGLING_END_RE.test(line)) return false;
  if (!next) return false;
  return next.length >= 30 || CONTENT_LINE_RE.test(next);
}

function parseDescription(text: string): Block[] {
  const blocks: Block[] = [];
  let bullets: string[] = [];
  // Paragraph lines under a section like "Skills" or "Benefits" are really
  // unmarked list items — providers drop the bullet markers.
  let section: string | null = null;

  const flushBullets = () => {
    if (bullets.length > 0) {
      blocks.push({ type: "list", items: bullets });
      bullets = [];
    }
  };

  const lines = text
    .replace(/\r\n/g, "\n")
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line && /[A-Za-z0-9]/.test(line));

  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    const next = lines[i + 1] ?? null;

    const bullet = BULLET_RE.exec(line);
    if (bullet) {
      bullets.push(bullet[1]);
      continue;
    }
    flushBullets();

    const meta = META_RE.exec(line);
    if (meta) {
      blocks.push({ type: "meta", label: meta[1], value: meta[2] });
      continue;
    }

    if (isHeading(line, next)) {
      const headingText = line.replace(/:\s*$/, "");
      section = headingText;
      blocks.push({ type: "heading", text: headingText });
      continue;
    }

    if (section && LIST_SECTION_RE.test(section)) {
      bullets.push(line);
      continue;
    }

    blocks.push({ type: "paragraph", text: line });
  }
  flushBullets();
  return blocks;
}

/** Renders an unformatted job description with lightweight, heuristic structure. */
export function JobDescription({ text }: { text: string }) {
  const blocks = parseDescription(text);

  return (
    <div className="flex flex-col gap-2">
      {blocks.map((block, index) => {
        if (block.type === "heading") {
          return (
            <h3
              key={index}
              className="mt-4 text-sm font-semibold tracking-tight text-slate-900 first:mt-0"
            >
              {block.text}
            </h3>
          );
        }
        if (block.type === "list") {
          return (
            <ul key={index} className="mt-1 flex list-disc flex-col gap-1.5 pl-5 text-sm leading-relaxed text-slate-600">
              {block.items.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          );
        }
        if (block.type === "meta") {
          return (
            <p key={index} className="text-sm leading-relaxed text-slate-600">
              <span className="font-semibold text-slate-900">{block.label}:</span> {block.value}
            </p>
          );
        }
        return (
          <p key={index} className="text-sm leading-relaxed text-slate-600">
            {block.text}
          </p>
        );
      })}
    </div>
  );
}
