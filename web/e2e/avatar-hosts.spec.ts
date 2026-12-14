import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import avatarHosts from "../src/lib/avatarHosts.json";
import { safeAvatarUrl } from "../src/features/profile/lib/profileDisplay";

const policies = JSON.parse(readFileSync(join(__dirname, "../csp.generated.json"), "utf8")) as Record<string, string>;

test("the app img-src is the avatar host list, nothing more and nothing less", () => {
  const imgSrc = policies.app?.split("; ").find((directive) => directive.startsWith("img-src "));
  expect(imgSrc).toBe(`img-src 'self' ${avatarHosts.map((host) => `https://${host}`).join(" ")}`);
});

test("the login and magic pages load no remote image", () => {
  for (const name of ["login", "magic"]) {
    expect(policies[name]?.split("; ")).toContain("img-src 'self'");
  }
});

test("safeAvatarUrl accepts what the CSP allows and nothing else", () => {
  expect(safeAvatarUrl("https://t.me/i/userpic/320/abc.jpg")).toBe("https://t.me/i/userpic/320/abc.jpg");
  expect(safeAvatarUrl("https://cdn4.cdn-telegram.org/file/abc.jpg")).not.toBeNull();
  expect(safeAvatarUrl("https://cdn1.telesco.pe/file/abc.jpg")).not.toBeNull();

  for (const rejected of [
    "https://telesco.pe/file/abc.jpg",
    "https://cdn-telegram.org/file/abc.jpg",
    "https://sub.t.me/i/userpic/320/abc.jpg",
    "https://t.me.evil.example/abc.jpg",
    "https://evil.example/t.me/abc.jpg",
    "http://t.me/i/userpic/320/abc.jpg",
    "https://t.me:8443/i/userpic/320/abc.jpg",
    "https://user:pass@t.me/i/userpic/320/abc.jpg",
    "data:image/png;base64,AAAA",
    "javascript:alert(1)",
    "not a url",
    "",
    null,
  ]) {
    expect(safeAvatarUrl(rejected), String(rejected)).toBeNull();
  }
});
