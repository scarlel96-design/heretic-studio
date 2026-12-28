export const LOCALE_FILES = [
  "en.json",
  "ko-KR.json",
  "ja.json",
  "zh-CN.json",
  "de.json",
  "es.json",
  "fr.json",
  "pt-BR.json",
] as const;

export async function loadLocalePacks(): Promise<Record<string, unknown>> {
  const entries = await Promise.all(
    LOCALE_FILES.map(async (name) => {
      const response = await fetch(`/locales/${encodeURIComponent(name)}`, { cache: "no-store" });
      if (!response.ok) {
        throw new Error(`Locale ${name} was not readable.`);
      }
      const data: unknown = await response.json();
      if (!data || typeof data !== "object" || Array.isArray(data)) {
        throw new Error(`Locale ${name} is not an object.`);
      }
      return [name.slice(0, -".json".length), data] as const;
    }),
  );
  return Object.fromEntries(entries);
}
