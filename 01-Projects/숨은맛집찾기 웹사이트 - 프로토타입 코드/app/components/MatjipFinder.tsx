"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import MatjipMap from "./MatjipMap";

const FOOD_TYPES = [
  { label: "한식", keyword: "한식", emoji: "🍚" },
  { label: "중식", keyword: "중식", emoji: "🥟" },
  { label: "일식", keyword: "일식", emoji: "🍣" },
  { label: "양식", keyword: "양식", emoji: "🍝" },
  { label: "고기/구이", keyword: "고기집", emoji: "🥩" },
  { label: "분식", keyword: "분식", emoji: "🍢" },
  { label: "술집", keyword: "술집", emoji: "🍻" },
  { label: "카페/디저트", keyword: "카페", emoji: "☕" },
] as const;

const OCCASIONS = [
  { label: "가족 모임", copy: "가족과 함께 가기 좋은", emoji: "👨‍👩‍👧" },
  { label: "친구 모임", copy: "친구들과 편하게 가기 좋은", emoji: "🧑‍🤝‍🧑" },
  { label: "데이트", copy: "분위기 좋은 데이트하기 좋은", emoji: "💕" },
  { label: "회식", copy: "다같이 회식하기 좋은", emoji: "🍺" },
  { label: "혼밥", copy: "혼자서도 편하게 갈 수 있는", emoji: "🧑" },
] as const;

const PURPOSES = [
  { label: "식사", emoji: "🍽️", keyword: "맛집" },
  { label: "음주", emoji: "🍻", keyword: "술집" },
] as const;

const RADIUS_OPTIONS = [
  { label: "도보 5분", meters: 400, travelMode: "walking" },
  { label: "도보 15분", meters: 1200, travelMode: "walking" },
  { label: "차로 5분", meters: 2500, travelMode: "driving" },
  { label: "차로 15분", meters: 6000, travelMode: "driving" },
] as const;

const BLOG_URL = "https://diary21462.tistory.com/";
const NAVER_BLOG_URL = "https://blog.naver.com/gold-jw0419";

// 운영자가 직접 다녀와서 네이버 블로그에 후기를 올린 곳.
// url이 비어 있으면 블로그 홈으로 연결된다. 새 글 발행할 때마다 여기에 한 줄씩 추가.
const REVIEWED_PLACES: { match: string; url: string }[] = [
  { match: "동네짬뽕", url: "https://blog.naver.com/gold-jw0419/224402086316" },
  { match: "신천궁전떡볶이", url: "https://blog.naver.com/gold-jw0419/224402686462" },
  { match: "갈비만", url: "https://blog.naver.com/gold-jw0419/224414821964" },
  { match: "속초옥", url: "https://blog.naver.com/gold-jw0419/224417201181" },
  { match: "돈화각", url: "https://blog.naver.com/gold-jw0419/224420048872" },
  { match: "롤링파스타", url: "https://blog.naver.com/gold-jw0419/224423376124" },
  { match: "샤부마스터", url: "https://blog.naver.com/gold-jw0419/224424112832" },
  { match: "산호참숯곰장어", url: "https://blog.naver.com/gold-jw0419/224428467567" },
  { match: "정안정", url: "https://blog.naver.com/gold-jw0419/224429784223" },
  { match: "임진각", url: "https://blog.naver.com/gold-jw0419/224430607039" },
  { match: "고기싸롱", url: "https://blog.naver.com/gold-jw0419/224439441672" },
  { match: "호탕한갈비탕", url: "https://blog.naver.com/gold-jw0419/224440361087" },
  { match: "달빛에구운고등어", url: "https://blog.naver.com/gold-jw0419/224452481859" },
  { match: "콘티80", url: "https://blog.naver.com/gold-jw0419/224460444911" },
  { match: "조돌칼국수", url: "https://blog.naver.com/gold-jw0419/224468605265" },
  { match: "은가비", url: "https://blog.naver.com/gold-jw0419/224469555513" },
  { match: "고령촌돼지찌개", url: "https://blog.naver.com/gold-jw0419/224474283859" },
  { match: "별꽃자리", url: "https://blog.naver.com/gold-jw0419/224477981600" },
  { match: "압구정떡볶이", url: "https://blog.naver.com/gold-jw0419/224487453658" },
  { match: "완뽕", url: "https://blog.naver.com/gold-jw0419/224496197811" },
  { match: "날마다좋은날", url: "https://blog.naver.com/gold-jw0419/224505365958" },
  { match: "정은실내포차", url: "https://blog.naver.com/gold-jw0419/224512147637" },
  { match: "아리찬", url: "https://blog.naver.com/gold-jw0419/224513837693" },
  { match: "헤이마", url: "https://blog.naver.com/gold-jw0419/224513837693" },
];

function reviewedPostUrl(name: string) {
  const normalized = name.replace(/\s/g, "");
  const hit = REVIEWED_PLACES.find((r) =>
    normalized.includes(r.match.replace(/\s/g, ""))
  );
  if (!hit) return null;
  return hit.url || NAVER_BLOG_URL;
}

// 구글 지도는 한국 정부 규제로 자동차/도보 "길찾기"(경로 계산) 자체를 지원하지 않아서
// (대중교통만 계산됨), 한국에서 실제로 동작하는 카카오맵 앱으로 길찾기를 연결한다.
function directionsUrl(
  originLat: number,
  originLng: number,
  destLat: number,
  destLng: number,
  destName: string,
  travelMode: string
) {
  const kakaoWebFallback = `https://map.kakao.com/link/to/${encodeURIComponent(
    destName
  )},${destLat},${destLng}`;

  if (typeof navigator !== "undefined" && /Android/i.test(navigator.userAgent)) {
    const by = travelMode === "walking" ? "FOOT" : "CAR";
    return `intent://route?sp=${originLat},${originLng}&ep=${destLat},${destLng}&by=${by}#Intent;scheme=kakaomap;package=net.daum.android.map;S.browser_fallback_url=${encodeURIComponent(
      kakaoWebFallback
    )};end`;
  }

  // 아이폰/PC: 카카오맵 웹 버전으로 연결 (앱이 있으면 아이폰은 카카오맵 앱 스킴도 지원하지만,
  // 웹 링크가 기기/브라우저에 상관없이 가장 안정적으로 열림)
  return kakaoWebFallback;
}

const FRANCHISE_BLOCKLIST = [
  "스타벅스", "이디야", "투썸플레이스", "커피빈", "폴바셋", "빽다방", "메가커피",
  "컴포즈커피", "할리스", "탐앤탐스", "매머드커피", "커피베이", "던킨",
  "맥도날드", "버거킹", "롯데리아", "kfc", "케이에프씨", "맘스터치", "서브웨이",
  "파리바게뜨", "뚜레쥬르", "배스킨라빈스",
  "교촌치킨", "bhc", "bbq", "굽네치킨", "네네치킨", "처갓집", "푸라닭", "또래오래",
  "도미노피자", "피자헛", "미스터피자", "파파존스",
  "아웃백", "빕스", "애슐리", "본죽", "본전다방", "김밥천국",
  "cu", "gs25", "세븐일레븐", "이마트24", "미니스톱",
  "설빙", "공차", "빙그레", "요거트아이스크림의정석",
];

type Place = {
  id: string;
  name: string;
  category: string;
  address: string;
  mapsUri: string;
  rating: number;
  userRatingCount: number;
  distance: number;
  lat: number;
  lng: number;
  photoNames: string[];
};

function isFranchise(name: string) {
  const normalized = name.toLowerCase().replace(/\s/g, "");
  return FRANCHISE_BLOCKLIST.some((b) => normalized.includes(b.replace(/\s/g, "")));
}

function haversineMeters(lat1: number, lng1: number, lat2: number, lng2: number) {
  const R = 6371000;
  const toRad = (d: number) => (d * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLng = toRad(lng2 - lng1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

async function searchGooglePlaces(
  keyword: string,
  lat: number,
  lng: number,
  radiusMeters: number
) {
  const res = await fetch("https://places.googleapis.com/v1/places:searchText", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Goog-Api-Key": process.env.NEXT_PUBLIC_GOOGLE_PLACES_API_KEY ?? "",
      "X-Goog-FieldMask":
        "places.id,places.displayName,places.formattedAddress,places.location,places.rating,places.userRatingCount,places.googleMapsUri,places.primaryTypeDisplayName,places.photos",
    },
    body: JSON.stringify({
      textQuery: keyword,
      locationBias: {
        circle: { center: { latitude: lat, longitude: lng }, radius: radiusMeters },
      },
      languageCode: "ko",
      regionCode: "KR",
      maxResultCount: 20,
    }),
  });

  if (!res.ok) throw new Error(`search failed: ${res.status}`);
  const data = await res.json();
  return (data.places ?? []) as any[];
}

function photoUrl(photoName: string, maxWidthPx = 500) {
  const apiKey = process.env.NEXT_PUBLIC_GOOGLE_PLACES_API_KEY ?? "";
  return `https://places.googleapis.com/v1/${photoName}/media?maxWidthPx=${maxWidthPx}&key=${apiKey}`;
}

function PillButton({
  active,
  onClick,
  children,
}: Readonly<{ active: boolean; onClick: () => void; children: React.ReactNode }>) {
  return (
    <motion.button
      onClick={onClick}
      whileHover={{ scale: 1.06 }}
      whileTap={{ scale: 0.94 }}
      transition={{ type: "spring", stiffness: 400, damping: 20 }}
      className={`rounded-full px-4 py-2 text-sm transition-colors ${
        active
          ? "bg-accent text-white shadow-sm shadow-accent/30"
          : "border border-border text-foreground hover:border-accent"
      }`}
    >
      {children}
    </motion.button>
  );
}

function Stepper({
  label,
  value,
  onChange,
  min = 0,
  max = 20,
}: Readonly<{
  label: string;
  value: number;
  onChange: (n: number) => void;
  min?: number;
  max?: number;
}>) {
  return (
    <div className="flex flex-col items-center gap-1.5 rounded-xl border border-border px-3 py-2.5">
      <span className="text-xs text-muted">{label}</span>
      <div className="flex items-center gap-2.5">
        <motion.button
          type="button"
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.9 }}
          onClick={() => onChange(Math.max(min, value - 1))}
          className="h-7 w-7 rounded-full border border-border text-sm hover:border-accent"
        >
          −
        </motion.button>
        <motion.span
          key={value}
          initial={{ scale: 1.3, opacity: 0.5 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ type: "spring", stiffness: 500, damping: 15 }}
          className="w-5 text-center text-sm font-semibold"
        >
          {value}
        </motion.span>
        <motion.button
          type="button"
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.9 }}
          onClick={() => onChange(Math.min(max, value + 1))}
          className="h-7 w-7 rounded-full border border-border text-sm hover:border-accent"
        >
          +
        </motion.button>
      </div>
    </div>
  );
}

function SearchingScene({ emoji }: Readonly<{ emoji: string }>) {
  const particles = [0, 1, 2, 3];
  return (
    <div className="relative mx-auto h-40 w-40">
      {/* 레이더 핑 */}
      {[0, 1, 2].map((i) => (
        <motion.div
          key={i}
          className="absolute inset-0 rounded-full border-2 border-accent/40"
          initial={{ scale: 0.3, opacity: 0.9 }}
          animate={{ scale: 1.4, opacity: 0 }}
          transition={{ duration: 2, repeat: Infinity, delay: i * 0.6, ease: "easeOut" }}
        />
      ))}

      {/* 회전 스캔 라인 */}
      <motion.div
        className="absolute inset-0 rounded-full"
        style={{
          background:
            "conic-gradient(from 0deg, transparent 0%, transparent 75%, var(--accent) 100%)",
          opacity: 0.3,
        }}
        animate={{ rotate: 360 }}
        transition={{ duration: 1.6, repeat: Infinity, ease: "linear" }}
      />

      {/* 떠다니는 음식 이모지 파티클 */}
      {particles.map((i) => {
        const angle = (i / particles.length) * Math.PI * 2;
        const radius = 58;
        const x = Math.cos(angle) * radius;
        const y = Math.sin(angle) * radius;
        return (
          <motion.div
            key={i}
            className="absolute left-1/2 top-1/2 text-xl"
            initial={{ x, y, opacity: 0, scale: 0.5 }}
            animate={{ opacity: [0, 1, 0], scale: [0.5, 1.1, 0.5] }}
            transition={{
              duration: 2,
              repeat: Infinity,
              delay: i * 0.4,
              ease: "easeInOut",
            }}
          >
            {emoji}
          </motion.div>
        );
      })}

      {/* 중앙 위치 핀 */}
      <motion.div
        className="absolute inset-0 flex items-center justify-center text-4xl"
        animate={{ y: [0, -6, 0] }}
        transition={{ duration: 1.2, repeat: Infinity, ease: "easeInOut" }}
      >
        📍
      </motion.div>
    </div>
  );
}

export default function MatjipFinder() {
  const [coords, setCoords] = useState<{ lat: number; lng: number } | null>(null);
  const [locating, setLocating] = useState(false);
  const [locationError, setLocationError] = useState<string | null>(null);

  const [adults, setAdults] = useState(2);
  const [teens, setTeens] = useState(0);
  const [children, setChildren] = useState(0);
  const [occasionIdx, setOccasionIdx] = useState(0);
  const [purposeIdx, setPurposeIdx] = useState(0);
  const [foodIdx, setFoodIdx] = useState(0);
  const [radiusIdx, setRadiusIdx] = useState(2);

  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);
  const [results, setResults] = useState<Place[]>([]);
  const [openPhotosId, setOpenPhotosId] = useState<string | null>(null);
  const [searchError, setSearchError] = useState<string | null>(null);

  const totalPeople = adults + teens + children;

  function requestLocation() {
    setLocating(true);
    setLocationError(null);
    if (!navigator.geolocation) {
      setLocationError("이 브라우저는 위치 확인을 지원하지 않아요.");
      setLocating(false);
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setCoords({ lat: pos.coords.latitude, lng: pos.coords.longitude });
        setLocating(false);
      },
      () => {
        setLocationError("위치 확인을 허용해주셔야 근처 맛집을 찾을 수 있어요.");
        setLocating(false);
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  }

  async function handleSearch() {
    if (!coords) {
      setLocationError("먼저 현재 위치를 확인해주세요.");
      return;
    }
    if (totalPeople < 1) {
      setLocationError("인원수를 1명 이상으로 설정해주세요.");
      return;
    }

    setLoading(true);
    setSearched(true);
    setSearchError(null);
    setResults([]);
    setOpenPhotosId(null);

    const foodKeyword = FOOD_TYPES[foodIdx].keyword;
    const purpose = PURPOSES[purposeIdx];
    const suffix = foodKeyword === purpose.keyword ? "" : ` ${purpose.keyword}`;
    const keyword = `${foodKeyword}${suffix}`;
    const radiusMeters = RADIUS_OPTIONS[radiusIdx].meters;

    try {
      const raw = await searchGooglePlaces(keyword, coords.lat, coords.lng, radiusMeters);

      const candidates: Place[] = raw
        .filter((p) => p.displayName?.text && !isFranchise(p.displayName.text))
        .map((p) => ({
          id: p.id,
          name: p.displayName.text as string,
          category: (p.primaryTypeDisplayName?.text as string) ?? "",
          address: (p.formattedAddress as string) ?? "",
          mapsUri: (p.googleMapsUri as string) ?? "#",
          rating: p.rating ?? 0,
          userRatingCount: p.userRatingCount ?? 0,
          lat: p.location.latitude as number,
          lng: p.location.longitude as number,
          photoNames: ((p.photos ?? []) as any[]).slice(0, 5).map((ph) => ph.name as string),
          distance: Math.round(
            haversineMeters(coords.lat, coords.lng, p.location.latitude, p.location.longitude)
          ),
        }))
        // 구글의 위치 검색은 "선호"일 뿐 하드 제한이 아니라서, 실제 거리로 반경을 다시 걸러줌
        .filter((p) => p.distance <= radiusMeters);

      // 별점 4.5 이상 + 리뷰 10개 이상인 곳 우선 (단순 5점 만점 하나짜리 리뷰에 휘둘리지 않도록)
      let quality = candidates.filter((p) => p.rating >= 4.5 && p.userRatingCount >= 10);
      if (quality.length < 5) {
        quality = candidates.filter((p) => p.rating >= 4.3 && p.userRatingCount >= 5);
      }
      if (quality.length < 3) {
        quality = candidates.filter((p) => p.rating > 0);
      }
      quality.sort((a, b) => b.rating - a.rating || b.userRatingCount - a.userRatingCount);

      setResults(quality.slice(0, 8));
    } catch {
      setSearchError("근처에서 맛집을 찾지 못했어요. 다른 음식 종류로 시도해보세요.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <div className="relative w-full max-w-xl">
        {/* 배경 장식 블러 블롭 */}
        <div
          aria-hidden
          className="pointer-events-none absolute -top-16 -right-10 -z-10 h-56 w-56 rounded-full bg-accent/20 blur-3xl"
        />
        <div
          aria-hidden
          className="pointer-events-none absolute -bottom-10 -left-10 -z-10 h-48 w-48 rounded-full bg-accent/10 blur-3xl"
        />

        <div className="rounded-3xl border border-border bg-card p-6 shadow-sm sm:p-8">
          {/* 위치 확인 */}
          <div className="mb-6">
            <div className="mb-2 text-sm font-medium text-muted">1. 현재 위치</div>
            {coords ? (
              <motion.div
                initial={{ opacity: 0, scale: 0.97 }}
                animate={{ opacity: 1, scale: 1 }}
                className="flex items-center justify-between rounded-xl bg-accent/10 px-4 py-3 text-sm"
              >
                <span className="flex items-center gap-1.5 font-medium text-accent">
                  <motion.span
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    transition={{ type: "spring", stiffness: 500, damping: 15 }}
                  >
                    📍
                  </motion.span>
                  위치 확인 완료
                </span>
                <button
                  onClick={requestLocation}
                  className="text-xs text-muted underline underline-offset-2 hover:text-accent"
                >
                  다시 확인
                </button>
              </motion.div>
            ) : (
              <motion.button
                onClick={requestLocation}
                disabled={locating}
                whileHover={{ scale: 1.01 }}
                whileTap={{ scale: 0.99 }}
                className="w-full rounded-xl border border-border bg-background px-4 py-3 text-sm font-medium hover:border-accent disabled:opacity-60"
              >
                {locating ? (
                  <span className="inline-flex items-center gap-2">
                    <motion.span
                      className="h-3.5 w-3.5 rounded-full border-2 border-accent/30 border-t-accent"
                      animate={{ rotate: 360 }}
                      transition={{ repeat: Infinity, duration: 0.7, ease: "linear" }}
                    />
                    위치 확인 중...
                  </span>
                ) : (
                  "📍 내 위치 확인하기"
                )}
              </motion.button>
            )}
            {locationError && (
              <motion.p
                initial={{ opacity: 0, y: -4 }}
                animate={{ opacity: 1, y: 0 }}
                className="mt-2 text-xs text-red-500"
              >
                {locationError}
              </motion.p>
            )}
          </div>

          {/* 인원 구성 */}
          <div className="mb-6">
            <div className="mb-2 text-sm font-medium text-muted">
              2. 인원 구성 <span className="text-accent">· 총 {totalPeople}명</span>
            </div>
            <div className="grid grid-cols-3 gap-2">
              <Stepper label="성인" value={adults} onChange={setAdults} min={0} />
              <Stepper label="청소년" value={teens} onChange={setTeens} min={0} />
              <Stepper label="어린이" value={children} onChange={setChildren} min={0} />
            </div>
          </div>

          {/* 모임 성격 */}
          <div className="mb-6">
            <div className="mb-2 text-sm font-medium text-muted">3. 모임 성격</div>
            <div className="flex flex-wrap gap-2">
              {OCCASIONS.map((o, i) => (
                <PillButton key={o.label} active={occasionIdx === i} onClick={() => setOccasionIdx(i)}>
                  <span className="mr-1">{o.emoji}</span>
                  {o.label}
                </PillButton>
              ))}
            </div>
          </div>

          {/* 목적: 식사/음주 */}
          <div className="mb-6">
            <div className="mb-2 text-sm font-medium text-muted">4. 목적</div>
            <div className="flex flex-wrap gap-2">
              {PURPOSES.map((p, i) => (
                <PillButton key={p.label} active={purposeIdx === i} onClick={() => setPurposeIdx(i)}>
                  <span className="mr-1">{p.emoji}</span>
                  {p.label}
                </PillButton>
              ))}
            </div>
          </div>

          {/* 음식 종류 */}
          <div className="mb-6">
            <div className="mb-2 text-sm font-medium text-muted">5. 먹고 싶은 음식</div>
            <div className="flex flex-wrap gap-2">
              {FOOD_TYPES.map((f, i) => (
                <PillButton key={f.label} active={foodIdx === i} onClick={() => setFoodIdx(i)}>
                  <span className="mr-1">{f.emoji}</span>
                  {f.label}
                </PillButton>
              ))}
            </div>
          </div>

          {/* 검색 반경 */}
          <div className="mb-8">
            <div className="mb-2 text-sm font-medium text-muted">6. 검색 반경</div>
            <div className="flex flex-wrap gap-2">
              {RADIUS_OPTIONS.map((r, i) => (
                <PillButton key={r.label} active={radiusIdx === i} onClick={() => setRadiusIdx(i)}>
                  {r.label}
                </PillButton>
              ))}
            </div>
          </div>

          <motion.button
            onClick={handleSearch}
            disabled={loading}
            whileHover={!loading ? { scale: 1.02 } : undefined}
            whileTap={!loading ? { scale: 0.98 } : undefined}
            className="w-full rounded-xl bg-accent px-4 py-3.5 text-base font-semibold text-white shadow-md shadow-accent/25 transition hover:opacity-90 disabled:opacity-50"
          >
            {loading ? (
              <span className="inline-flex items-center justify-center gap-2">
                <motion.span
                  className="h-4 w-4 rounded-full border-2 border-white/30 border-t-white"
                  animate={{ rotate: 360 }}
                  transition={{ repeat: Infinity, duration: 0.7, ease: "linear" }}
                />
                숨은 맛집 찾는 중...
              </span>
            ) : (
              "숨은 맛집 찾기"
            )}
          </motion.button>
        </div>
      </div>

      {/* 결과 */}
      <AnimatePresence>
        {searched && (
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className="mt-8 w-full max-w-xl"
          >
            {loading && (
              <div className="flex flex-col items-center gap-3 py-8 text-center text-sm text-muted">
                <SearchingScene emoji={FOOD_TYPES[foodIdx].emoji} />
                {OCCASIONS[occasionIdx].copy} {FOOD_TYPES[foodIdx].label} {PURPOSES[purposeIdx].keyword}을
                찾고 있어요...
              </div>
            )}

            {!loading && searchError && (
              <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">
                {searchError}
              </p>
            )}

            {!loading && !searchError && results.length === 0 && (
              <p className="rounded-xl bg-background px-4 py-6 text-center text-sm text-muted">
                근처 {RADIUS_OPTIONS[radiusIdx].label} 거리 안에서는 조건에 맞는 곳을 찾지 못했어요. 검색
                반경을 넓히거나 다른 음식 종류로 시도해보세요.
              </p>
            )}

            {!loading && results.length > 0 && (
              <>
                <h2 className="mb-2 text-lg font-bold">
                  {totalPeople}명이서 {OCCASIONS[occasionIdx].copy} 별점 좋은 {FOOD_TYPES[foodIdx].label}{" "}
                  {PURPOSES[purposeIdx].keyword}
                </h2>
                <div className="mb-4 flex flex-wrap gap-1.5 text-xs text-muted">
                  {adults > 0 && (
                    <span className="rounded-full bg-secondary px-2.5 py-1">성인 {adults}</span>
                  )}
                  {teens > 0 && (
                    <span className="rounded-full bg-secondary px-2.5 py-1">청소년 {teens}</span>
                  )}
                  {children > 0 && (
                    <span className="rounded-full bg-secondary px-2.5 py-1">어린이 {children}</span>
                  )}
                  <span className="rounded-full bg-secondary px-2.5 py-1">{RADIUS_OPTIONS[radiusIdx].label} 이내</span>
                </div>
                {coords && (
                  <MatjipMap
                    center={coords}
                    places={results.map((p) => ({ id: p.id, name: p.name, lat: p.lat, lng: p.lng }))}
                  />
                )}
                <div className="flex flex-col gap-3">
                  {results.map((p, i) => (
                    <motion.div
                      key={p.id}
                      initial={{ opacity: 0, y: 14 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: i * 0.06, type: "spring", stiffness: 300, damping: 26 }}
                      whileHover={{ y: -3, scale: 1.01 }}
                      className="rounded-2xl border border-border bg-card p-4 shadow-sm transition-colors hover:border-accent hover:shadow-lg hover:shadow-accent/10"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <a
                            href={p.mapsUri}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="font-semibold hover:text-accent hover:underline"
                          >
                            {p.name}
                          </a>
                          <div className="mt-0.5 text-xs text-muted">{p.category}</div>
                        </div>
                        <div className="flex shrink-0 flex-col items-end gap-1">
                          {p.rating > 0 && (
                            <span className="whitespace-nowrap rounded-full bg-accent/10 px-2.5 py-1 text-xs font-medium text-accent">
                              ⭐ {p.rating.toFixed(1)}{" "}
                              <span className="text-muted">({p.userRatingCount})</span>
                            </span>
                          )}
                          <span className="text-[10px] text-muted">{p.distance}m</span>
                        </div>
                      </div>
                      <div className="mt-2 text-xs text-muted">{p.address}</div>
                      {reviewedPostUrl(p.name) && (
                        <a
                          href={reviewedPostUrl(p.name)!}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="mt-3 flex items-center justify-center gap-1.5 rounded-xl bg-accent/10 px-3 py-2 text-xs font-semibold text-accent transition hover:bg-accent/20"
                        >
                          ✍️ 운영자가 직접 다녀온 솔직 후기 보기
                        </a>
                      )}
                      <div className="mt-3 flex gap-2">
                        <a
                          href={
                            coords
                              ? directionsUrl(
                                  coords.lat,
                                  coords.lng,
                                  p.lat,
                                  p.lng,
                                  p.name,
                                  RADIUS_OPTIONS[radiusIdx].travelMode
                                )
                              : p.mapsUri
                          }
                          target="_blank"
                          rel="noopener noreferrer"
                          className="flex-1 rounded-xl bg-accent px-3 py-2 text-center text-xs font-semibold text-white transition hover:opacity-90"
                        >
                          🧭 길찾기 (경로 보기)
                        </a>
                        <a
                          href={BLOG_URL}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="flex-1 rounded-xl border border-accent px-3 py-2 text-center text-xs font-semibold text-accent transition hover:bg-accent/10"
                        >
                          📖 {p.name} 가는 길에 읽을거리
                        </a>
                      </div>

                      {p.photoNames.length > 0 && (
                        <>
                          <button
                            type="button"
                            onClick={() =>
                              setOpenPhotosId(openPhotosId === p.id ? null : p.id)
                            }
                            className="mt-2 w-full rounded-xl border border-border px-3 py-2 text-center text-xs font-medium text-foreground transition hover:border-accent"
                          >
                            📷 사진/메뉴 보기 ({p.photoNames.length}장)
                            {openPhotosId === p.id ? " ▲" : " ▼"}
                          </button>
                          <AnimatePresence>
                            {openPhotosId === p.id && (
                              <motion.div
                                initial={{ opacity: 0, height: 0 }}
                                animate={{ opacity: 1, height: "auto" }}
                                exit={{ opacity: 0, height: 0 }}
                                className="overflow-hidden"
                              >
                                <div className="mt-2 flex gap-2 overflow-x-auto pb-1">
                                  {p.photoNames.map((name) => (
                                    // eslint-disable-next-line @next/next/no-img-element
                                    <img
                                      key={name}
                                      src={photoUrl(name)}
                                      alt={`${p.name} 사진`}
                                      loading="lazy"
                                      className="h-32 w-32 shrink-0 rounded-xl object-cover"
                                    />
                                  ))}
                                </div>
                              </motion.div>
                            )}
                          </AnimatePresence>
                        </>
                      )}
                    </motion.div>
                  ))}
                </div>
              </>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
