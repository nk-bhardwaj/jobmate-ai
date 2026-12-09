export type AuthMode = "login" | "signup";

export function AuthToggle({
  mode,
  onChange,
}: {
  mode: AuthMode;
  onChange: (mode: AuthMode) => void;
}) {
  return (
    <div
      role="group"
      aria-label="Authentication mode"
      className="grid grid-cols-2 gap-1 rounded-xl bg-slate-100 p-1"
    >
      {(["login", "signup"] as const).map((m) => {
        const active = mode === m;
        return (
          <button
            key={m}
            type="button"
            onClick={() => onChange(m)}
            aria-pressed={active}
            className={`min-h-11 rounded-lg px-3 py-2.5 text-xs font-semibold transition-all duration-150 ${
              active
                ? "bg-white text-slate-900"
                : "text-slate-500 hover:text-slate-900"
            }`}
          >
            {m === "login" ? "Sign in" : "Create account"}
          </button>
        );
      })}
    </div>
  );
}
