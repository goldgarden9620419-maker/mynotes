import type { MetadataRoute } from "next";

import { FEATURED_IDS } from "./problems/featured";

// suneungjam.com은 www.suneungjam.com으로 308 리디렉션되므로, 사이트맵에는 최종 주소(www)를 쓴다.
const BASE_URL = "https://www.suneungjam.com";

const paths = ["", "/about", "/guide", "/problems", "/guide/study-tips", "/guide/english-grammar", "/guide/english-blank", "/guide/english-order", "/guide/english-insertion", "/guide/english-main-idea", "/guide/math-sequence", "/guide/math-differentiation", "/guide/math-integration", "/guide/math-probability", "/guide/math-trigonometry", "/privacy-policy", "/terms"];

export default function sitemap(): MetadataRoute.Sitemap {
  const all = [...paths, ...FEATURED_IDS.map((id) => `/problems/${id}`)];
  return all.map((path) => ({
    url: `${BASE_URL}${path}`,
    lastModified: new Date(),
  }));
}
