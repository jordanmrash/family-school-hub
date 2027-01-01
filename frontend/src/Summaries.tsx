import { TriangleAlert } from "lucide-react";
import { useState } from "react";
import { checkHardware, type AiProgram, type Hardware, type Settings } from "./data";
import { box, Connect, Field, Out, plain, Steps } from "./forms";

type Choice = "" | "builtin" | "gemini" | "own";
const CHOICES: [Choice, string, string][] = [
  ["builtin", "Built in", "Free and private. Runs on this computer, and nothing is sent anywhere."],
  ["", "No summaries", "You read teacher emails in Gmail as usual."],
  ["gemini", "Google Gemini", "Free and quick to set up. Teacher emails are sent to Google."],
  [
    "own",
    "My own AI",
    "AI that runs at home, such as Ollama or LM Studio. Emails stay on your own computer or network.",
  ],
];

/** Who writes the summaries, and the sign-up that choice needs. */
export function Summaries({
  settings,
  change,
  saved,
  keep,
  builtin,
}: {
  settings: Settings;
  change: (part: Partial<Settings>) => void;
  saved: Set<string>;
  keep: (name: string) => void;
  builtin: boolean;
}) {
  const chosen: Choice = settings.summaries ? (settings.summarizer ?? "gemini") : "";
  return (
    <>
      <p className="secondary text-sm">
        AI can turn teacher emails into short summaries, with dates and anything you need to do. It’s optional.
        Everything else works without it.
      </p>
      <fieldset className="space-y-3">
        <legend className="sr-only">Who writes the summaries?</legend>
        {CHOICES.filter(([id]) => id !== "builtin" || builtin).map(([id, name, about]) => (
          <label key={id} className="flex gap-3 items-start text-sm">
            <input
              type="radio"
              name="summarizer"
              className="mt-0.5 w-4 h-4 shrink-0"
              checked={id === chosen}
              onChange={() => change(id ? { summaries: true, summarizer: id } : { summaries: false })}
            />
            <span>
              <span className="font-semibold">{name}</span>
              <span className="block muted">{about}</span>
            </span>
          </label>
        ))}
      </fieldset>
      {chosen === "own" && <OwnAiForm saved={saved.has("own-ai")} onSaved={() => keep("own-ai")} />}
      {chosen === "gemini" && <GeminiForm saved={saved.has("gemini")} onSaved={() => keep("gemini")} />}
    </>
  );
}

function GeminiForm({ saved, onSaved }: { saved: boolean; onSaved: () => void }) {
  const [key, setKey] = useState(""),
    [agreed, setAgreed] = useState(false);
  return (
    <Connect
      saved={saved}
      savedText="Gemini is connected"
      button="Connect Gemini"
      busy="Checking…"
      disabled={!agreed}
      onSaved={() => {
        setKey("");
        onSaved();
      }}
      body={() => ({ kind: "gemini", key, agreed })}
    >
      <div className="warning rounded-xl p-4 text-sm space-y-2">
        <p className="font-bold flex gap-2 items-center">
          <TriangleAlert className="w-4 h-4 shrink-0" aria-hidden />
          Before you turn this on
        </p>
        <ul className="list-disc pl-5 space-y-1">
          <li>
            The text of teacher emails is sent to Google, along with parents’ first names and your kids’ names, grades
            and schools.
          </li>
          <li>
            On the free tier, Google may use it to improve its products, and people at Google may read it. Google asks
            people not to send sensitive or personal information this way.
          </li>
          <li>
            The app holds back emails that mention topics such as health, counseling, special education or discipline.
            It looks for certain words, so it can miss some.
          </li>
        </ul>
        <label className="flex gap-3 items-start font-semibold">
          <input
            type="checkbox"
            className="mt-0.5 w-4 h-4"
            checked={agreed}
            onChange={e => setAgreed(e.target.checked)}
          />
          I understand, and I want to send teacher emails to Gemini.
        </label>
      </div>
      <Steps
        items={[
          <>
            Open <Out to="https://aistudio.google.com/apikey">Google AI Studio</Out> and sign in.
          </>,
          "Choose Create API key, then copy the key and paste it below.",
        ]}
      />
      <Field label="Gemini API key" type="password" value={key} onChange={e => setKey(e.target.value)} required />
    </Connect>
  );
}

const TURN_ON: Record<string, string> = {
  Ollama: "Open it, then choose Check again.",
  "LM Studio":
    "Open its Developer tab and turn on Start server. In its settings, also choose to run the server when you log in, so it’s ready for each update. Then choose Check again.",
  Jan: "In its settings, open Local API Server, choose a model and select Start Server. Then choose Check again.",
};

/** Points to AI that's already here, or suggests one setup. It only looks: it never downloads or installs anything. */
function HardwareCheck({ use }: { use: (address: string, model: string) => void }) {
  const [found, setFound] = useState<Hardware | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [chosen, setChosen] = useState({ address: "", model: "" });
  const pick = (p: AiProgram, model: string) => {
    setChosen({ address: p.address, model });
    use(p.address, model);
  };
  const look = async () => {
    setBusy(true);
    setError("");
    setChosen({ address: "", model: "" });
    try {
      const h = await checkHardware(),
        up = h.programs.filter(p => p.running);
      setFound(h);
      if (h.ready && h.model) pick(up.find(p => p.name === "Ollama")!, h.model);
      else if (up.length === 1 && (up[0].locked || up[0].models.length === 1)) pick(up[0], up[0].models[0] ?? "");
    } catch (x) {
      setError((x as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const ollama = found?.programs.find(p => p.name === "Ollama");
  // Someone with another program doesn't need Ollama too.
  const suggest = found?.fits && !found.ready && !found.programs.some(p => p.name !== "Ollama" || p.models.length > 0);
  return (
    <div className="subtle rounded-xl p-4 space-y-3 text-sm">
      <p className="font-bold">Not sure what to use?</p>
      {!found && (
        <p>
          The app can look for AI programs on this computer, check its memory, graphics and disk space, and suggest a
          free setup. The results stay on this computer.
        </p>
      )}
      {found && (
        <div role="status" className="space-y-3">
          <p className="muted">This computer: {found.computer}</p>
          {found.programs.map(p => (
            <div key={p.address} className="space-y-1">
              <p className="font-semibold">
                You already have {p.name}
                {p.running ? ", and it’s running." : ", but its server isn’t on."}
              </p>
              {!p.running && <p>{TURN_ON[p.name] ?? "Open it and start its server, then choose Check again."}</p>}
              {p.running && p.locked && (
                <p>
                  It asks for a key. Enter {p.name}’s API key below. If you leave the model name blank, the app shows
                  you which models it has.
                </p>
              )}
              {p.running && !p.locked && !p.models.length && !(suggest && p === ollama) && (
                <p>
                  It has no models that run on this computer yet. Download one in {p.name}
                  {found.size ? `, about ${found.size} GB or smaller` : ""}, then choose Check again.
                </p>
              )}
              {p.models.length > 0 && (
                <label className="block space-y-1">
                  <span>
                    Choose one of its models
                    {found.size ? `. For this computer, one of about ${found.size} GB or smaller is a good size` : ""}.
                  </span>
                  <select
                    className={box}
                    value={chosen.address === p.address ? chosen.model : ""}
                    onChange={e => e.target.value && pick(p, e.target.value)}
                  >
                    <option value="">Choose</option>
                    {p.models.map(m => (
                      <option key={m}>{m}</option>
                    ))}
                  </select>
                </label>
              )}
              {p.running && p.locked && chosen.address !== p.address && (
                <button type="button" className={plain} onClick={() => pick(p, "")}>
                  Use {p.name}
                </button>
              )}
              {chosen.address === p.address && (
                <p className="font-semibold">
                  {p.name}’s details are filled in below.{!p.locked && " Choose Connect my AI."}
                </p>
              )}
            </div>
          ))}
          {!found.fits &&
            (found.programs.some(p => p.running) ? (
              <p>AI may be slow on this computer. {found.reason}</p>
            ) : (
              <>
                <p className="font-semibold">This computer isn’t a good fit for running AI.</p>
                <p>
                  {found.reason} You can choose Google Gemini or No summaries above. If another computer at home runs
                  AI, connect to it below.
                </p>
              </>
            ))}
          {suggest && (
            <>
              <p>
                <span className="font-semibold">Suggested: Ollama with the model </span>
                <code className="font-semibold break-all">{found.model}</code>. {found.reason}
              </p>
              <Steps
                items={[
                  ...(ollama
                    ? []
                    : [
                        <>
                          Download and open <Out to="https://ollama.com/download">Ollama</Out>. It’s free, and you don’t
                          need an Ollama account.
                        </>,
                      ]),
                  <>
                    Open Terminal on a Mac, or PowerShell on Windows. Paste this and press Return to download the model
                    ({found.size} GB):{" "}
                    <code className="block mt-1 font-semibold break-all select-all">ollama pull {found.model}</code>
                  </>,
                  "When it finishes, choose Check again.",
                ]}
              />
            </>
          )}
        </div>
      )}
      {error && (
        <p role="alert" className="danger rounded-xl p-3">
          {error}
        </p>
      )}
      <button type="button" className={plain} disabled={busy} onClick={look}>
        {busy ? "Checking…" : found ? "Check again" : "Check this computer"}
      </button>
    </div>
  );
}

function OwnAiForm({ saved, onSaved }: { saved: boolean; onSaved: () => void }) {
  const [address, setAddress] = useState("http://localhost:11434"),
    [model, setModel] = useState(""),
    [key, setKey] = useState("");
  return (
    <Connect
      saved={saved}
      savedText="Your own AI is connected"
      button="Connect my AI"
      busy="Trying it out… this can take a few minutes"
      onSaved={() => {
        setKey("");
        onSaved();
      }}
      body={() => ({ kind: "own-ai", address, model, key })}
    >
      <HardwareCheck
        use={(a, m) => {
          setAddress(a);
          setModel(m);
        }}
      />
      <p className="font-bold text-sm">Connect your AI</p>
      <Steps
        items={[
          "Start your AI program and its local server. It needs to offer an OpenAI-compatible address, as Ollama, LM Studio, oMLX, Jan, Lemonade, llama.cpp and Unsloth do.",
          "Pick a model that runs on your own computer. Some programs also offer cloud models, which would send your emails to another company. The app refuses the ones it can recognize.",
          "Enter the details below. The app tries it with a made-up email.",
        ]}
      />
      <Field
        label="Address"
        value={address}
        onChange={e => setAddress(e.target.value)}
        hint="Usually http://localhost:11434 for Ollama, http://localhost:1234 for LM Studio and http://localhost:8000 for oMLX. It has to be on this computer or your own network."
        required
      />
      <Field
        label="Model name"
        value={model}
        onChange={e => setModel(e.target.value)}
        hint="Exactly as your AI program shows it. If you leave this blank, the app looks up what’s there."
      />
      <Field
        label="API key (optional)"
        type="password"
        value={key}
        onChange={e => setKey(e.target.value)}
        hint="Only if your AI program asks for one."
      />
      <p className="text-xs muted">
        The AI has to be running when the app updates. Emails about private topics are summarized too, because they stay
        on your own computer or network.
      </p>
    </Connect>
  );
}
