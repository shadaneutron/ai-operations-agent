import type { Api } from "./api";
import type { Lang, Strings } from "./i18n";

/** Props every page receives from the app shell. */
export interface PageProps {
  api: Api;
  t: Strings;
  lang: Lang;
}
