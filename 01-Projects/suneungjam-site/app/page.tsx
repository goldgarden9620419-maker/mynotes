import Link from "next/link";
import QuizApp from "./components/QuizApp";
import InstallPrompt from "./components/InstallPrompt";
import AffirmationCard from "./components/AffirmationCard";
import AdSenseScript from "./components/AdSenseScript";
import { TYPE_GUIDES } from "./guide/guides";
import problemsData from "../data/problems.json";
import { renderUnderlinedText } from "./components/renderUnderline";

type DailyProblem = {
  id: string;
  subject: "english" | "math";
  type: string;
  date: string;
  prompt: string;
  passage?: string;
  givenSentence?: string;
  choices: string[];
  answerIndex: number;
  explanation: string;
  concept?: string;
};

// 어제까지 올라온 문제 중 가장 최근 날짜의 영어 1문제와 수학 1문제를 읽을 수 있는 해설로 보여 준다.
// 오늘 푸는 문제의 정답이 미리 보이지 않도록 오늘 날짜 문제는 제외한다.
function latestPastSamples() {
  const all = problemsData as DailyProblem[];
  const today = new Date().toLocaleDateString("sv-SE", { timeZone: "Asia/Seoul" });
  const dates = [...new Set(all.map((p) => p.date))].filter((d) => d < today).sort();
  const last = dates[dates.length - 1];
  if (!last) return null;
  const pick = (subject: "english" | "math", preferred: string) =>
    all.find((p) => p.date === last && p.subject === subject && p.type === preferred) ??
    all.find((p) => p.date === last && p.subject === subject);
  return { date: last, english: pick("english", "주제"), math: pick("math", "미분") };
}

function dateLabel(iso: string) {
  const [, m, d] = iso.split("-");
  return `${Number(m)}월 ${Number(d)}일`;
}

const steps = [
  {
    title: "1. 오늘의 문제 풀기",
    body: "영어 5문제, 수학 5문제가 매일 새벽 새로 올라와요. 정답을 맞히면 자동으로 다음 문제로 넘어가서, 끊기지 않고 짧은 시간에 몰아서 풀 수 있어요.",
  },
  {
    title: "2. 틀리면 그 자리에서 해설 확인",
    body: "오답이 나오면 바로 그 문제 아래에 해설이 펼쳐져요. 영어는 지문에 나온 어려운 단어 뜻을, 수학은 풀이에 쓰인 핵심 개념을 함께 보여줘서 왜 틀렸는지 바로 이해할 수 있어요.",
  },
  {
    title: "3. 오답만 모아 복습·PDF 저장",
    body: "틀린 문제는 자동으로 저장돼서, '복습' 페이지에서 오늘 틀린 문제만 모아 다시 보거나 PDF로 인쇄해 노트처럼 들고 다니며 볼 수 있어요.",
  },
];

const faqs = [
  {
    q: "실제 수능 기출문제인가요?",
    a: "아니요. 평가원 기출문제 원문을 그대로 가져오지 않아요. 실제 수능 출제 패턴(문항 유형·난이도)을 참고해서 AI가 매일 새로운 문제를 만들어요.",
  },
  {
    q: "문제는 하루에 몇 개씩 나오나요?",
    a: "매일 새벽 영어 5문제(어법·빈칸추론·순서·문장삽입·주제)와 수학 5문제(수열·미분·적분·확률과통계·삼각함수), 총 10문제가 새로 추가돼요.",
  },
  {
    q: "틀린 문제는 어떻게 다시 볼 수 있나요?",
    a: "문제를 풀다 틀리면 그 문제가 자동으로 저장돼요. 화면 하단이나 결과 화면의 '복습' 버튼을 누르면 오늘 틀린 문제만 모아서 보여주고, PDF로 인쇄도 할 수 있어요.",
  },
  {
    q: "로그인이 필요한가요?",
    a: "아니요. 로그인 없이 바로 풀 수 있어요. 오답 기록은 서버가 아니라 브라우저에만 임시로 저장되기 때문에, 다른 기기나 브라우저에서는 이어지지 않아요.",
  },
];

export default function Home() {
  const sample = latestPastSamples();
  return (
    <div className="flex min-h-dvh w-full flex-1 flex-col items-center justify-center gap-5 px-4 py-6 sm:gap-8 sm:py-10">
      <AdSenseScript />
      <InstallPrompt />
      <div className="flex max-w-md flex-col items-center text-center">
        <span className="motion-safe:animate-pulse rounded-full bg-secondary px-3 py-1 text-xs font-semibold text-accent sm:px-4 sm:text-sm">
          🔥 매일 새로운 5문제
        </span>
        <h1 className="text-balance mt-3 text-2xl font-extrabold leading-snug tracking-tight sm:mt-4 sm:text-4xl">
          &ldquo;공부할 시간이 없다&rdquo;는
          <br />
          핑계, <span className="text-accent">오늘부로 끝.</span>
        </h1>
        <p className="mt-2 text-sm leading-relaxed text-muted sm:mt-3 sm:text-base">
          버스에서, 쉬는 시간에, 잠들기 전 1~2분. 영어·수학 딱 5문제면 충분해요.
        </p>
      </div>

      <QuizApp />

      <AffirmationCard />

      <section className="w-full max-w-2xl px-4 pb-4 pt-6">
        <h2 className="mb-6 text-center text-lg font-bold sm:text-xl">이용 방법</h2>
        <div className="flex flex-col gap-4">
          {steps.map((s) => (
            <div key={s.title} className="rounded-2xl border border-border bg-card p-5">
              <h3 className="mb-1.5 font-semibold">{s.title}</h3>
              <p className="text-sm leading-relaxed text-muted">{s.body}</p>
            </div>
          ))}
        </div>
      </section>

      {sample && (
        <section className="w-full max-w-2xl px-4 pb-6">
          <h2 className="mb-2 text-center text-lg font-bold sm:text-xl">어제의 문제 해설 ({dateLabel(sample.date)})</h2>
          <p className="mb-5 text-center text-sm leading-relaxed text-muted">
            이미 지난 문제 가운데 영어와 수학을 하나씩 골라 정답과 해설을 풀어 두었어요. 풀이 방식이 궁금할 때 먼저 읽어 보세요.
          </p>
          <div className="flex flex-col gap-4">
            {[sample.english, sample.math].map(
              (p) =>
                p && (
                  <article key={p.id} className="rounded-2xl border border-border bg-card p-5 text-left">
                    <span className="inline-block rounded-full bg-secondary px-3 py-1 text-xs font-semibold text-accent">
                      {p.subject === "english" ? "영어" : "수학"} · {p.type}
                    </span>
                    <h3 className="mt-3 text-sm font-semibold">{p.prompt}</h3>
                    {p.givenSentence && (
                      <p className="mt-2 rounded-xl border border-border bg-secondary p-3 text-sm italic">{p.givenSentence}</p>
                    )}
                    {p.passage && (
                      <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-foreground/90">
                        {renderUnderlinedText(p.passage)}
                      </p>
                    )}
                    <ol className="mt-3 flex flex-col gap-1 text-sm text-muted">
                      {p.choices.map((c, i) => (
                        <li key={i} className={i === p.answerIndex ? "font-semibold text-accent" : ""}>
                          {i + 1}. {c}
                          {i === p.answerIndex && " ← 정답"}
                        </li>
                      ))}
                    </ol>
                    <p className="mt-3 text-sm leading-relaxed text-muted">{p.explanation}</p>
                    {p.concept && (
                      <p className="mt-2 rounded-lg bg-secondary px-3 py-2 text-xs font-medium text-accent">💡 {p.concept}</p>
                    )}
                  </article>
                ),
            )}
          </div>
        </section>
      )}

      <section className="w-full max-w-2xl px-4 pb-6">
        <h2 className="mb-2 text-center text-lg font-bold sm:text-xl">유형별 풀이법 가이드</h2>
        <p className="mb-6 text-center text-sm text-muted">
          문제를 풀다 막혔다면, 유형별로 어떤 순서로 접근하면 좋은지 확인해 보세요.
        </p>
        <div className="grid gap-3 sm:grid-cols-2">
          {TYPE_GUIDES.map((g) => (
            <Link
              key={g.slug}
              href={`/guide/${g.slug}`}
              className="rounded-2xl border border-border bg-card p-4 transition hover:border-accent"
            >
              <p className="text-xs font-semibold text-accent">{g.subject}</p>
              <p className="mt-1 text-sm font-semibold">{g.type} 문제 푸는 법</p>
            </Link>
          ))}
        </div>
        <p className="mt-4 text-center text-sm">
          <Link href="/guide/study-tips" className="text-accent hover:underline">
            짬 시간에 수능 공부하는 법 →
          </Link>
        </p>
      </section>

      <section className="w-full max-w-2xl px-4 pb-6">
        <h2 className="mb-6 text-center text-lg font-bold sm:text-xl">자주 묻는 질문</h2>
        <div className="flex flex-col gap-3">
          {faqs.map((f) => (
            <details
              key={f.q}
              className="group rounded-2xl border border-border bg-card p-5 open:pb-5"
            >
              <summary className="cursor-pointer list-none font-medium marker:content-none">
                <span className="flex items-center justify-between gap-3">
                  {f.q}
                  <span className="text-muted transition-transform group-open:rotate-45">+</span>
                </span>
              </summary>
              <p className="mt-3 text-sm leading-relaxed text-muted">{f.a}</p>
            </details>
          ))}
        </div>
      </section>

      <footer className="flex flex-col items-center gap-2 text-center text-xs text-muted">
        <p>© 2026 수능잼(suneungjam.com) · 실제 기출문제가 아닌, 출제 경향을 참고해 새로 만든 연습문제입니다.</p>
        <div className="flex flex-wrap justify-center gap-x-4 gap-y-1">
          <Link href="/about" className="hover:text-accent hover:underline">
            서비스 소개
          </Link>
          <Link href="/guide" className="hover:text-accent hover:underline">
            풀이법 가이드
          </Link>
          <Link href="/problems" className="hover:text-accent hover:underline">
            문제와 해설 모음
          </Link>
          <Link href="/privacy-policy" className="hover:text-accent hover:underline">
            개인정보처리방침
          </Link>
          <Link href="/terms" className="hover:text-accent hover:underline">
            이용약관
          </Link>
        </div>
      </footer>
    </div>
  );
}
