export type AuthMode = "login" | "signup";

export function AuthToggle({
  mode,
  onChange,
}: {
  mode: AuthMode;
  onChange: (mode: AuthMode) => void;
}) {
  return (
    <div className="grid grid-cols-2 gap-1 border border-border bg-background-secondary p-1">
      {(["login", "signup"] as const).map((m) => (
        <button
          key={m}
          type="button"
          onClick={() => onChange(m)}
          aria-pressed={mode === m}
          className={`px-3 py-2 text-sm font-medium transition-colors ${
            mode === m ? "border border-border bg-surface text-foreground" : "text-muted"
          }`}
        >
          {m === "login" ? "Sign in" : "Register"}
        </button>
      ))}
    </div>
  );
}
