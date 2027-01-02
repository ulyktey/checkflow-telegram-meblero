import React from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

type Dialog = { id: string; title: string; type: string };
type TelegramSource = { id: number; chat_id: string; title: string; chat_type: string; polling_enabled: boolean; poll_interval_minutes: number; poll_status: string; last_successful_poll_at?: string | null; next_poll_at?: string | null; last_poll_error_code?: string | null };
type TelegramStatus = {
  connection_state: string;
  phone_hint: string | null;
  sources: TelegramSource[];
  updated_at: string | null;
};
type ProviderStatus = { provider: "openai"; configured: boolean; credential_source: "environment" | "missing" };
type OpenAIUsage = { totals: Array<{ model: string; calls: number; input_tokens: number; cached_input_tokens: number; output_tokens: number; cost_usd: number | null }>; daily: Array<{ day: string; model: string; input_tokens: number; output_tokens: number; cost_usd: number | null }> };
type IngestionStatus = {
  sources: TelegramSource[];
};
type AlbumMedia = { id: number; mime_type: string | null; size_bytes: number | null; download_state: string };
type AlbumMessage = { row_id: number; message_id: number; sent_at: string; sender_id: string | null; text: string | null; media: AlbumMedia[] };
type ReceiptAlbum = {
  id: number;
  grouped_id: string | null;
  label_candidate: string | null;
  label_source: string;
  association_status: string;
  label_evidence: Array<{ text?: string; message_id?: number; kind: string }>;
  messages: AlbumMessage[];
};
type Project = { id: number; name: string; created_from: string; created_at: string; receipt_count: number; is_archived: boolean };
type ProjectSubreceipt = { receipt_date: string | null; amount_candidate: string | null; amount_role: string; amount_confidence: string; payable_total: string | null; currency: string | null; evidence_text: string };
type ProjectReceipt = { labels: string[]; media_id: number | null; text_receipt_id: number | null; client_payment_id: number | null; payment_kind: "advance" | "client_payment" | null; source_type: "image" | "text" | "client_payment"; source_text: string | null; message_id: number; sent_at: string; sender_id: string | null; receipt_date: string | null; payable_total: string | null; currency: string | null; status: string; payment_mark: string | null; download_state: string; extraction_status: string; receipt_breakdown: ProjectSubreceipt[] };
type AppView = "settings" | "inbox" | "projects" | "review" | "export" | "reports";
type ProjectSummary = {
  project_id: number; project_name: string; created_at: string | null; amount_check_count: number;
  counts: { confirmed_paid: number; payment_unverified: number; needs_review: number; possible_duplicate: number; duplicate: number; rejected: number };
  totals_by_currency: Array<{ currency: string; confirmed_paid: string; payment_unverified: string }>;
  received_from_client_by_currency: Array<{ currency: string; total: string; payment_count: number }>;
};
type UnassignedMedia = {
  media_id: number; mime_type: string | null; size_bytes: number | null; download_state: string;
  message_id: number; sent_at: string; text: string | null; chat_id: string; sender_id: string | null; grouped_id: string | null;
  label_candidate: string | null; association_status: string | null;
  label_evidence: Array<{ text?: string; message_id?: number; kind: string }>;
};
type UnassignedTextMessage = {
  message_row_id: number; message_id: number; sent_at: string; sender_id: string | null; text: string;
  analysis_state: string | null; classification: "expense" | "client_payment" | "not_expense" | "unclear" | null;
  confidence: string | null; suggested_amount: string | null; suggested_project: string | null;
  suggested_payment_kind: "advance" | "client_payment" | null;
  analysis_evidence: string | null; analysis_error_code: string | null;
};
type IgnoredTextMessage = { message_row_id: number; message_id: number; sent_at: string; text: string; classification: string | null; confidence: string | null; evidence_text: string | null };
type ExtractionRecord = {
  media_id: number; message_id: number; sent_at: string; mime_type: string | null;
  download_state: string; extraction_status: string; attempt_count: number; last_error_code: string | null;
  document_type: string | null; receipt_date: string | null; amount_candidate: string | null;
  amount_role: string | null; amount_confidence: string | null; payable_total: string | null;
  currency: string | null; printed_project_label: string | null; payment_mark: string | null;
  evidence_text: string | null; uncertainty_reason: string | null; model: string | null;
  prompt_version: string | null; review_status: string | null;
  receipt_breakdown: Array<{ receipt_date: string | null; amount_candidate: string | null; amount_role: string; amount_confidence: string; payable_total: string | null; currency: string | null; evidence_text: string }>;
};
type ReceiptBreakdownItem = { receipt_date: string | null; amount_candidate: string | null; amount_role: string; amount_confidence: string; payable_total: string | null; currency: string | null; evidence_text: string };
type ReviewQueueItem = {
  media_id: number; mime_type: string | null; download_state: string; message_id: number;
  sent_at: string; sender_id: string | null; project_id: number | null; source_text: string | null; chat_label: string | null; status: string;
  payable_total: string | null; currency: string | null; amount_missing: boolean; extraction_status: string;
};
type ReviewEvent = { id: number; reviewer_email: string; action: string; before: Record<string, unknown>; after: Record<string, unknown>; created_at: string };
type ReviewDetail = {
  media_id: number; image_url: string; mime_type: string | null; download_state: string;
  message_id: number; sent_at: string; sender_id: string | null; source_text: string | null; chat_id: string;
  chat_title: string | null; grouped_id: string | null; chat_label: string | null;
  label_source: string; association_status: string; label_evidence: Array<{text?: string; message_id?: number}>;
  extraction_status: string; last_error_code: string | null;
  extraction: {document_type: string | null; receipt_date: string | null; payable_total: string | null; currency: string | null; amount_candidate: string | null; amount_role: string | null; amount_confidence: string | null; printed_project_label: string | null; payment_mark: string | null; evidence_text: string | null; uncertainty_reason: string | null; model: string | null; prompt_version: string | null; receipt_breakdown: ReceiptBreakdownItem[]};
  review: {status: string; document_type: string | null; receipt_date: string | null; payable_total: string | null; currency: string | null; payment_mark: string | null; project_id: number | null; project_name: string | null; duplicate_of_media_id: number | null; confirmation_source: string | null};
  exact_duplicate_of_media_id: number | null;
  possible_duplicate_matches: Array<{match_id: number; media_id: number; message_id: number; sent_at: string; similarity_score: number; reasons: string[]; payable_total: string | null; currency: string | null; project_name: string | null}>;
  history: ReviewEvent[];
};
type ReviewDraft = { payable_total: string; currency: string; receipt_date: string; document_type: string; payment_mark: string; project_id: string };
type ConfirmationOptions = { title: string; message: string; confirmLabel?: string; tone?: "danger" | "primary" };

const labels: Record<string, string> = {
  idle: "Очікує", queued: "У черзі", running: "Виконується", error: "Помилка",
  connected: "Підключено", disconnected: "Не підключено", reauth_required: "Потрібно підключити повторно",
  configured: "Налаштовано", missing: "Не налаштовано", needs_review: "Потребує перевірки",
  resolved: "Визначено", none: "Немає", pending: "Очікує обробки", confirmed: "Підтверджено",
  rejected: "Відхилено", possible_duplicate: "Можливий дублікат", duplicate: "Дублікат",
  confirmed_paid: "Підтверджено й оплачено", payment_unverified: "Оплату не перевірено",
  extracted: "Оброблено", processing: "Обробляється", retry_wait: "Очікує повторної спроби",
  downloaded: "Завантажено", failed: "Не вдалося завантажити", paid: "Оплачено", unpaid: "Не оплачено",
  partial: "Частково оплачено", unknown: "Невідомо", receipt: "Чек", invoice: "Рахунок",
  order_confirmation: "Підтвердження замовлення", other: "Інше", album_caption: "Підпис до альбому",
  adjacent_text: "Сусіднє повідомлення", telegram_label: "Знайдено в Telegram",
  reviewer: "Додано вручну", channel: "Канал", group: "Група", user: "Особистий чат",
  payable_total: "Сума до сплати", subtotal: "Проміжна сума", tax: "Податок",
  high: "висока", medium: "середня", low: "низька",
  settings: "Налаштування", inbox: "Вхідні", projects: "Проєкти", review: "Перевірка",
  enabled: "Увімкнено", true: "Так", false: "Ні", amount_missing: "Не вказано суму",
  no_label: "Без підпису", needs_setup: "Потрібне налаштування", no_source: "Джерело не обрано",
  none_found: "Не знайдено", local: "Локальний режим", environment: "Змінні середовища",
  workspace: "Робочий простір", message: "повідомлення", messages: "повідомлень",
  fields_updated: "Дані виправлено", review_confirmed: "Чек підтверджено", receipt_rejected: "Чек відхилено",
  retry: "Повторна спроба", no_media: "Немає файлу", not_found: "Не знайдено",
  correction_saved: "Виправлення збережено", duplicate_resolved: "Дублікат оброблено",
  auto_confirmed: "Автоматично підтверджено",
  automatic_extraction: "Автоматичне розпізнавання",
  reprocessing_requested: "Запитано повторне розпізнавання",
  change: "Здача", tendered: "Видано готівкою", moderate: "помірна",
};

const errorMessages: Record<string, string> = {
  invalid_receipt_label: "Введіть лейбл до 80 символів без дужок.",
  receipt_label_not_found: "Цей лейбл уже змінено або прибрано. Оновіть список чеків.",
  unauthenticated: "Потрібна автентифікація.", invalid_access_identity: "Цьому користувачу не дозволено доступ.",
  csrf_or_forbidden: "Запит відхилено: перевірте джерело запиту та спробуйте ще раз.",
  audit_unavailable: "Не вдалося записати подію аудиту.", storage_unavailable: "Не вдалося звернутися до бази даних.",
  not_found: "Запитаний запис не знайдено.", method_not_allowed: "Ця дія недоступна.",
  validation_error: "Перевірте введені дані.", request_failed: "Не вдалося виконати запит.",
  invalid_export_status: "Оберіть доступний статус чека.", invalid_date_range: "Початкова дата має бути не пізніше кінцевої.",
  invalid_review_status: "Оберіть доступний статус перевірки.",
  payable_total_required: "Вкажіть суму до сплати.", valid_currency_required: "Вкажіть валюту чека.",
  project_required: "Оберіть проєкт для чека.", project_archived: "Архівний проєкт не можна вибрати для нових чеків.",
  telegram_disconnected: "Спочатку підключіть обліковий запис Telegram.", source_not_selected: "Спочатку оберіть чат або канал.",
  poll_in_progress: "Перевірка джерела вже виконується або очікує в черзі.",
  source_change_confirmation_required: "Підтвердіть зміну джерела.", dialog_not_accessible: "Обліковий запис Telegram не має доступу до цього чату.",
  invalid_phone: "Telegram не прийняв цей номер телефону.", telegram_rate_limited: "Telegram просить зачекати перед наступною спробою.",
  resend_unavailable: "Telegram поки не надав іншого способу доставки коду.", resend_too_early: "Зачекайте вказаний час, перш ніж запитувати код повторно.",
  telegram_unavailable: "Не вдалося зв’язатися з Telegram. Спробуйте пізніше.", challenge_not_found: "Запит на вхід не знайдено. Почніть знову.",
  challenge_expired: "Час запиту на вхід минув. Почніть знову.", too_many_attempts: "Забагато спроб. Почніть вхід у Telegram знову.",
  code_required: "Введіть код входу з Telegram.", invalid_code: "Неправильний код входу Telegram.",
  code_expired: "Термін дії коду минув. Почніть знову.", invalid_2fa_password: "Неправильний пароль двоетапної перевірки Telegram.",
  login_incomplete: "Не вдалося завершити вхід у Telegram.", telegram_reauth_required: "Підключіть обліковий запис Telegram повторно.",
  dialog_permission_denied: "Підключений обліковий запис не має доступу до цього чату.",
  extraction_unavailable: "Не вдалося отримати дані розпізнавання.", review_not_found: "Запис для перевірки не знайдено.",
  extraction_in_progress: "Чек уже стоїть у черзі або розпізнається.", analysis_in_progress: "Повідомлення вже стоїть у черзі або розпізнається.",
  extraction_not_found: "Для цього чека ще немає попереднього результату розпізнавання.",
  duplicate_not_reprocessable: "Точний дублікат зображення не можна обробити повторно.",
  project_not_found: "Проєкт не знайдено.", duplicate_target_required: "Оберіть чек, з яким пов’язаний дублікат.",
  project_name_collision: "Проєкт із такою назвою вже існує.", invalid_project_name: "Введіть назву проєкту довжиною до 120 символів.",
  project_required: "Оберіть проєкт або перевірте назву нового проєкту.",
  invalid_client_payment_amount: "Сума надходження має бути більшою за нуль.",
};

function labelFor(value: string | null | undefined): string {
  if (!value) return "—";
  return labels[value] ?? errorMessages[value] ?? "Інше";
}

function reviewStateLabel(status: string, extractionStatus: string, total: string | null, currency: string | null, confirmationSource?: string | null): string {
  if (status === "confirmed" && confirmationSource === "automatic_extraction") return "Автоматично підтверджено";
  if (["queued", "processing", "retry_wait"].includes(extractionStatus)) return "Обробляється";
  if (status === "extracted") return "Розпізнано";
  if (status === "pending" && extractionStatus === "extracted") {
    if (total && !currency) return "Суму розпізнано · не визначено валюту";
    if (total) return "Розпізнано";
    return "Потрібно перевірити суму";
  }
  return labelFor(status);
}

function quantity(value: number, one: string, few: string, many: string): string {
  const form = new Intl.PluralRules("uk-UA").select(value);
  return `${value} ${form === "one" ? one : form === "few" ? few : many}`;
}

function formatUAH(value: string | number): string {
  const amount = typeof value === "number" ? value : Number(value);
  return `${new Intl.NumberFormat("uk-UA", { maximumFractionDigits: 2 }).format(Number.isFinite(amount) ? amount : 0)} грн`;
}

function localDate(value: string): string {
  return new Date(value).toLocaleString("uk-UA");
}

const historyFieldNames: Record<string, string> = {
  document_type: "Тип документа", receipt_date: "Дата чека", payable_total: "Сума до сплати",
  currency: "Валюта", payment_mark: "Статус оплати", project_id: "ID проєкту",
  project_name: "Назва проєкту", status: "Статус", duplicate_of_media_id: "ID чека-дубліката",
  is_duplicate: "Це дублікат", confirmation_source: "Джерело підтвердження",
};

function localizedHistory(record: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(Object.entries(record).map(([key, value]) => [
    historyFieldNames[key] ?? key,
    typeof value === "string" && labels[value] ? labels[value] : value,
  ]));
}

async function api<T>(path: string, options: RequestInit = {}, csrfToken?: string): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body) headers.set("Content-Type", "application/json");
  if (csrfToken) headers.set("X-CSRF-Token", csrfToken);
  const response = await fetch(path, { ...options, headers, credentials: "same-origin", cache: "no-store" });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = payload.detail ?? payload;
    const code = typeof error.code === "string" ? error.code : "";
    const apiError = new Error(errorMessages[code] ?? "Не вдалося виконати запит. Перевірте з’єднання та спробуйте ще раз.") as Error & { code?: string };
    apiError.code = code;
    throw apiError;
  }
  return payload as T;
}

function App() {
  const [view, setView] = React.useState<AppView>(() => {
    const route = window.location.hash.slice(1);
    return ["settings", "projects", "review", "export", "reports"].includes(route) ? route as AppView : "projects";
  });
  const [initialLoading, setInitialLoading] = React.useState(true);
  const [csrfToken, setCsrfToken] = React.useState("");
  const [status, setStatus] = React.useState<TelegramStatus | null>(null);
  const [providerStatus, setProviderStatus] = React.useState<ProviderStatus | null>(null);
  const [openAIUsage, setOpenAIUsage] = React.useState<OpenAIUsage | null>(null);
  const [pollStatus, setPollStatus] = React.useState<IngestionStatus | null>(null);
  const [albums, setAlbums] = React.useState<ReceiptAlbum[]>([]);
  const [projects, setProjects] = React.useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = React.useState<number | null>(null);
  const [textReceiptAssignments, setTextReceiptAssignments] = React.useState<Record<number, string>>({});
  const [imageReceiptAssignments, setImageReceiptAssignments] = React.useState<Record<number, string>>({});
  const [clientPaymentAssignments, setClientPaymentAssignments] = React.useState<Record<number, string>>({});
  const [showProjectCreate, setShowProjectCreate] = React.useState(false);
  const [renamingProjectId, setRenamingProjectId] = React.useState<number | null>(null);
  const [renamingProjectName, setRenamingProjectName] = React.useState("");
  const [projectReceipts, setProjectReceipts] = React.useState<ProjectReceipt[]>([]);
  const [labelEditingKey, setLabelEditingKey] = React.useState<string | null>(null);
  const [newReceiptLabel, setNewReceiptLabel] = React.useState("");
  const [editingOriginalReceiptLabel, setEditingOriginalReceiptLabel] = React.useState<string | null>(null);
  const [projectLoading, setProjectLoading] = React.useState(false);
  const [projectReviewModal, setProjectReviewModal] = React.useState(false);
  const [projectHasMore, setProjectHasMore] = React.useState(false);
  const [projectLoadingMore, setProjectLoadingMore] = React.useState(false);
  const [projectReceiptDateFrom, setProjectReceiptDateFrom] = React.useState("");
  const [projectReceiptDateTo, setProjectReceiptDateTo] = React.useState("");
  const [projectReceiptDateBasis, setProjectReceiptDateBasis] = React.useState<"message" | "receipt">("message");
  const [projectReceiptLabel, setProjectReceiptLabel] = React.useState("");
  const projectReceiptFiltersRef = React.useRef({ dateFrom: "", dateTo: "", dateBasis: "message" as "message" | "receipt", label: "" });
  const [reviewSearch, setReviewSearch] = React.useState("");
  const [reviewStatusFilter, setReviewStatusFilter] = React.useState("actionable");
  const [reviewDateFrom, setReviewDateFrom] = React.useState("");
  const [reviewDateTo, setReviewDateTo] = React.useState("");
  const [reviewProjectId, setReviewProjectId] = React.useState("");
  const reviewFiltersRef = React.useRef({ dateFrom: "", dateTo: "", projectId: "" });
  const [unassignedSearch, setUnassignedSearch] = React.useState("");
  const [projectSummaries, setProjectSummaries] = React.useState<ProjectSummary[]>([]);
  const [projectPage, setProjectPage] = React.useState(1);
  const [projectPageSize, setProjectPageSize] = React.useState(10);
  const [projectSearch, setProjectSearch] = React.useState("");
  const [projectSortOrder, setProjectSortOrder] = React.useState<"newest" | "oldest" | "problems">("newest");
  const [reportProjectIds, setReportProjectIds] = React.useState<number[]>([]);
  const [reportFrom, setReportFrom] = React.useState("");
  const [reportTo, setReportTo] = React.useState("");
  const [reportMonth, setReportMonth] = React.useState("");
  const [reportResult, setReportResult] = React.useState<{ rows: ProjectSummary[]; from: string; to: string } | null>(null);
  const [exportFrom, setExportFrom] = React.useState("");
  const [exportTo, setExportTo] = React.useState("");
  const [exportMonth, setExportMonth] = React.useState("");
  const [exportProjectIds, setExportProjectIds] = React.useState<number[]>([]);
  const [unassigned, setUnassigned] = React.useState<UnassignedMedia[]>([]);
  const [unassignedHasMore, setUnassignedHasMore] = React.useState(false);
  const [unassignedMessages, setUnassignedMessages] = React.useState<UnassignedTextMessage[]>([]);
  const [unassignedMessagesHasMore, setUnassignedMessagesHasMore] = React.useState(false);
  const [ignoredTextMessages, setIgnoredTextMessages] = React.useState<IgnoredTextMessage[]>([]);
  const [reviewHasMore, setReviewHasMore] = React.useState(false);
  const [extractions, setExtractions] = React.useState<ExtractionRecord[]>([]);
  const [reviewQueue, setReviewQueue] = React.useState<ReviewQueueItem[]>([]);
  const [reviewDetail, setReviewDetail] = React.useState<ReviewDetail | null>(null);
  const [reviewDraft, setReviewDraft] = React.useState<ReviewDraft | null>(null);
  const [imageZoom, setImageZoom] = React.useState(1);
  const [duplicateTargetId, setDuplicateTargetId] = React.useState("");
  const [newProjectName, setNewProjectName] = React.useState("");
  const [assignments, setAssignments] = React.useState<Record<number, string>>({});
  const [textReceiptDrafts, setTextReceiptDrafts] = React.useState<Record<number, { projectId: string; amount: string }>>({});
  const [dialogs, setDialogs] = React.useState<Dialog[]>([]);
  const [selectedDialog, setSelectedDialog] = React.useState("");
  const [confirmation, setConfirmation] = React.useState<ConfirmationOptions | null>(null);
  const confirmationResolver = React.useRef<((confirmed: boolean) => void) | null>(null);
  const confirmationCancelButton = React.useRef<HTMLButtonElement | null>(null);
  const confirmationOpener = React.useRef<HTMLElement | null>(null);
  const [sourceIntervals, setSourceIntervals] = React.useState<Record<number, number>>({});
  const [apiId, setApiId] = React.useState("");
  const [apiHash, setApiHash] = React.useState("");
  const [phone, setPhone] = React.useState("");
  const [challengeId, setChallengeId] = React.useState("");
  const [phoneHint, setPhoneHint] = React.useState("");
  const [resendSeconds, setResendSeconds] = React.useState(0);
  const [nextDeliveryMethod, setNextDeliveryMethod] = React.useState<string | null>(null);
  const [code, setCode] = React.useState("");
  const [twoFactorPassword, setTwoFactorPassword] = React.useState("");
  const [needsTwoFactor, setNeedsTwoFactor] = React.useState(false);
  const [message, setMessage] = React.useState("");
  const [error, setError] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const pollSuccessMarker = pollStatus?.sources.filter((source) => source.last_successful_poll_at).map((source) => `${source.id}:${source.last_successful_poll_at}`).join("|") ?? "";
  const pollBusy = pollStatus?.sources.some((source) => source.poll_status === "queued" || source.poll_status === "running") ?? false;

  function settleConfirmation(confirmed: boolean) {
    confirmationResolver.current?.(confirmed);
    confirmationResolver.current = null;
    setConfirmation(null);
    window.setTimeout(() => confirmationOpener.current?.focus(), 0);
  }

  function askConfirmation(options: ConfirmationOptions): Promise<boolean> {
    return new Promise((resolve) => {
      confirmationOpener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      confirmationResolver.current = resolve;
      setConfirmation(options);
    });
  }

  React.useEffect(() => {
    if (!confirmation) return;
    confirmationCancelButton.current?.focus();
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        settleConfirmation(false);
      }
      if (event.key === "Tab") {
        event.preventDefault();
        const active = document.activeElement;
        const confirmButton = document.querySelector<HTMLButtonElement>(".confirmation-dialog-confirm");
        if (active === confirmButton) confirmationCancelButton.current?.focus();
        else confirmButton?.focus();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [confirmation]);

  React.useEffect(() => {
    if (resendSeconds <= 0) return;
    const timer = window.setTimeout(() => setResendSeconds((seconds) => Math.max(0, seconds - 1)), 1000);
    return () => window.clearTimeout(timer);
  }, [resendSeconds]);

  const refreshStatus = React.useCallback(async () => {
    const result = await api<TelegramStatus>("/api/v1/settings/telegram/status");
    setStatus(result);
    setSourceIntervals(Object.fromEntries(result.sources.map((source) => [source.id, source.poll_interval_minutes])));
    const currentPoll = await api<IngestionStatus>("/api/v1/poll/status");
    setPollStatus(currentPoll);
  }, []);

  const refreshProviderSettings = React.useCallback(async () => {
    const result = await api<ProviderStatus>("/api/v1/settings/provider");
    setProviderStatus(result);
  }, []);

  const refreshOpenAIUsage = React.useCallback(async () => {
    const result = await api<OpenAIUsage>("/api/v1/settings/provider/usage");
    setOpenAIUsage(result);
  }, []);

  const refreshAlbums = React.useCallback(async () => {
    const result = await api<{ albums: ReceiptAlbum[] }>("/api/v1/albums?limit=30");
    setAlbums(result.albums);
  }, []);

  const refreshProjectData = React.useCallback(async () => {
    const [projectResult, receiptResult, messageResult, ignoredResult] = await Promise.all([
      api<{ projects: Project[] }>("/api/v1/projects"),
      api<{ receipts: UnassignedMedia[]; pagination?: { has_more: boolean } }>("/api/v1/unassigned?limit=100"),
      api<{ messages: UnassignedTextMessage[]; pagination?: { has_more: boolean } }>("/api/v1/unassigned/text-messages?limit=100"),
      api<{ messages: IgnoredTextMessage[] }>("/api/v1/text-messages/ignored?limit=100"),
    ]);
    setProjects(projectResult.projects);
    setUnassigned(receiptResult.receipts);
    setUnassignedHasMore(receiptResult.pagination?.has_more ?? false);
    setUnassignedMessages(messageResult.messages);
    setUnassignedMessagesHasMore(messageResult.pagination?.has_more ?? false);
    setIgnoredTextMessages(ignoredResult.messages);
  }, []);

  const refreshProjectSummaries = React.useCallback(async () => {
    const result = await api<{ projects: ProjectSummary[] }>("/api/v1/projects/summaries");
    setProjectSummaries(result.projects);
  }, []);

  const refreshExtractions = React.useCallback(async () => {
    const result = await api<{ extractions: ExtractionRecord[] }>("/api/v1/extractions?limit=100");
    setExtractions(result.extractions);
  }, []);

  const refreshReviewQueue = React.useCallback(async () => {
    const filters = reviewFiltersRef.current;
    const params = new URLSearchParams({ limit: "100", status: "all" });
    if (filters.dateFrom) params.set("date_from", filters.dateFrom);
    if (filters.dateTo) params.set("date_to", filters.dateTo);
    if (filters.projectId) params.set("project_id", filters.projectId);
    const result = await api<{ receipts: ReviewQueueItem[]; pagination?: { has_more: boolean } }>(`/api/v1/receipts/review-queue?${params}`);
    setReviewQueue(result.receipts);
    setReviewHasMore(result.pagination?.has_more ?? false);
  }, []);

  async function loadMoreReviewQueue() {
    const filters = reviewFiltersRef.current;
    const params = new URLSearchParams({ limit: "100", offset: String(reviewQueue.length), status: "all" });
    if (filters.dateFrom) params.set("date_from", filters.dateFrom);
    if (filters.dateTo) params.set("date_to", filters.dateTo);
    if (filters.projectId) params.set("project_id", filters.projectId);
    const result = await api<{ receipts: ReviewQueueItem[]; pagination: { has_more: boolean } }>(`/api/v1/receipts/review-queue?${params}`);
    setReviewQueue((current) => [...current, ...result.receipts]);
    setReviewHasMore(result.pagination.has_more);
  }

  function applyReviewFilters(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (reviewDateFrom && reviewDateTo && reviewDateFrom > reviewDateTo) {
      setError(errorMessages.invalid_date_range);
      return;
    }
    reviewFiltersRef.current = { dateFrom: reviewDateFrom, dateTo: reviewDateTo, projectId: reviewProjectId };
    setReviewQueue([]);
    void act(refreshReviewQueue);
  }

  function clearReviewFilters() {
    setReviewDateFrom("");
    setReviewDateTo("");
    setReviewProjectId("");
    reviewFiltersRef.current = { dateFrom: "", dateTo: "", projectId: "" };
    setReviewQueue([]);
    void act(refreshReviewQueue);
  }

  async function loadMoreUnassigned() {
    const result = await api<{ receipts: UnassignedMedia[]; pagination: { has_more: boolean } }>(`/api/v1/unassigned?limit=100&offset=${unassigned.length}`);
    setUnassigned((current) => [...current, ...result.receipts]);
    setUnassignedHasMore(result.pagination.has_more);
  }

  async function loadMoreUnassignedMessages() {
    const result = await api<{ messages: UnassignedTextMessage[]; pagination: { has_more: boolean } }>(`/api/v1/unassigned/text-messages?limit=100&offset=${unassignedMessages.length}`);
    setUnassignedMessages((current) => [...current, ...result.messages]);
    setUnassignedMessagesHasMore(result.pagination.has_more);
  }

  React.useEffect(() => {
    let active = true;
    api<{ csrf_token: string }>("/api/v1/csrf")
      .then(async (result) => {
        if (!active) return;
        setCsrfToken(result.csrf_token);
        await refreshStatus();
        await refreshProviderSettings().catch((reason: Error) => setError(reason.message));
        await refreshOpenAIUsage().catch((reason: Error) => setError(reason.message));
        await refreshAlbums();
        await refreshProjectData();
        await refreshProjectSummaries();
        await refreshExtractions();
        await refreshReviewQueue();
      })
      .catch((reason: Error) => setError(reason.message))
      .finally(() => { if (active) setInitialLoading(false); });
    return () => { active = false; };
  }, [refreshStatus, refreshProviderSettings, refreshOpenAIUsage, refreshAlbums, refreshProjectData, refreshProjectSummaries, refreshExtractions, refreshReviewQueue]);

  React.useEffect(() => {
    const syncRoute = () => {
      const route = window.location.hash.slice(1);
      setView(["settings", "projects", "review", "export", "reports"].includes(route) ? route as AppView : "projects");
      setProjectReviewModal(false);
    };
    window.addEventListener("hashchange", syncRoute);
    return () => window.removeEventListener("hashchange", syncRoute);
  }, []);

  React.useEffect(() => {
    if (!projectReviewModal) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setProjectReviewModal(false);
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [projectReviewModal]);

  React.useEffect(() => {
    void refreshProjectSummaries().catch(() => undefined);
  }, [projects, refreshProjectSummaries]);

  React.useEffect(() => {
    let active = true;
    const timer = window.setInterval(() => {
      api<IngestionStatus>("/api/v1/poll/status")
        .then((result) => { if (active) setPollStatus(result); })
        .catch(() => undefined);
    }, pollBusy ? 3000 : 15000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [pollBusy]);

  React.useEffect(() => {
    if (pollSuccessMarker) {
      void refreshAlbums().catch(() => undefined);
      void refreshProjectData().catch(() => undefined);
      void refreshProjectSummaries().catch(() => undefined);
      void refreshExtractions().catch(() => undefined);
      void refreshReviewQueue().catch(() => undefined);
    }
  }, [pollSuccessMarker, refreshAlbums, refreshProjectData, refreshProjectSummaries, refreshExtractions, refreshReviewQueue]);

  React.useEffect(() => {
    if (extractions.some((item) => ["queued", "processing", "retry_wait"].includes(item.extraction_status))) {
      const timer = window.setInterval(() => {
        void refreshExtractions().then(refreshProjectSummaries).catch(() => undefined);
        void refreshReviewQueue().catch(() => undefined);
      }, 4000);
      return () => window.clearInterval(timer);
    }
  }, [extractions, refreshExtractions, refreshReviewQueue, refreshProjectSummaries]);

  const activeReviewMediaId = reviewDetail && ["queued", "processing", "retry_wait"].includes(reviewDetail.extraction_status)
    ? reviewDetail.media_id : null;
  React.useEffect(() => {
    if (activeReviewMediaId === null) return;
    const timer = window.setInterval(() => {
      void api<ReviewDetail>(`/api/v1/receipts/${activeReviewMediaId}`).then((result) => {
        setReviewDetail(result);
        if (!["queued", "processing", "retry_wait"].includes(result.extraction_status)) {
          setReviewDraft({
            payable_total: result.review.payable_total ?? "", currency: result.review.currency ?? "",
            receipt_date: result.review.receipt_date ?? "", document_type: result.review.document_type ?? "unknown",
            payment_mark: result.review.payment_mark ?? "unknown",
            project_id: result.review.project_id ? String(result.review.project_id) : "",
          });
          void Promise.all([refreshReviewQueue(), refreshProjectData(), refreshProjectSummaries(), refreshSelectedProjectReceipts()]);
        }
      }).catch(() => undefined);
    }, 4000);
    return () => window.clearInterval(timer);
  }, [activeReviewMediaId, refreshReviewQueue, refreshProjectData, refreshProjectSummaries, refreshSelectedProjectReceipts]);

  React.useEffect(() => {
    if (!unassignedMessages.some((item) => item.analysis_state === "processing")) return;
    const timer = window.setInterval(() => {
      void refreshProjectData().catch(() => undefined);
      void refreshProjectSummaries().catch(() => undefined);
    }, 4000);
    return () => window.clearInterval(timer);
  }, [unassignedMessages, refreshProjectData, refreshProjectSummaries]);

  async function act(operation: () => Promise<void>) {
    setBusy(true);
    setError("");
    setMessage("");
    try { await operation(); }
    catch (reason) {
      const message = reason instanceof Error ? reason.message : "Сталася помилка.";
      setError(message);
      const errorCode = reason instanceof Error ? (reason as Error & { code?: string }).code : undefined;
      if (["challenge_expired", "too_many_attempts"].includes(errorCode ?? "")) {
        setChallengeId("");
        setNextDeliveryMethod(null);
        setResendSeconds(0);
        setNeedsTwoFactor(false);
        setCode("");
        setTwoFactorPassword("");
      }
    }
    finally { setBusy(false); }
  }

  function refreshAction(operation: () => Promise<void>) {
    void act(async () => { await operation(); setMessage("Дані оновлено з бази даних."); });
  }

  function beginLogin(event: React.FormEvent) {
    event.preventDefault();
    void act(async () => {
      const result = await api<{ challenge_id: string; phone_hint: string; delivery_method: string; next_delivery_method: string | null; resend_after_seconds: number | null }>(
        "/api/v1/settings/telegram/start",
        { method: "POST", body: JSON.stringify({ api_id: Number(apiId), api_hash: apiHash, phone_number: phone }) },
        csrfToken,
      );
      setChallengeId(result.challenge_id);
      setPhoneHint(result.phone_hint);
      setNextDeliveryMethod(result.next_delivery_method);
      setResendSeconds(result.resend_after_seconds ?? 0);
      const deliveryInstructions: Record<string, string> = {
        telegram_app: "Перевірте службове повідомлення від Telegram на іншому пристрої, де відкрито цей акаунт.",
        sms: `Перевірте SMS на номері ${result.phone_hint}.`,
        call: `Очікуйте дзвінок на номер ${result.phone_hint}.`,
        flash_call: `Перевірте журнал дзвінків номера ${result.phone_hint}.`,
        missed_call: `Перевірте журнал дзвінків номера ${result.phone_hint}.`,
        email: "Перевірте пошту, прив’язану до Telegram-акаунта.",
        email_setup_required: "Telegram просить спершу налаштувати пошту для входу.",
        fragment_sms: "Telegram спрямував код через Fragment.",
      };
      const deliveryLabels: Record<string, string> = {
        telegram_app: "повідомленням у Telegram",
        sms: "SMS",
        call: "дзвінком",
        flash_call: "коротким дзвінком",
        missed_call: "пропущеним дзвінком",
        email: "електронною поштою",
        fragment_sms: "через Fragment",
      };
      setMessage(deliveryInstructions[result.delivery_method] ?? `Telegram прийняв запит для номера ${result.phone_hint}, але спосіб доставки не визначено.`);
      if (result.next_delivery_method) setMessage((current) => `${current} Якщо код не надійде, через ${result.resend_after_seconds ?? 0} с можна запросити його ${deliveryLabels[result.next_delivery_method] ?? "іншим способом"}.`);
      else setMessage((current) => `${current} Telegram поки не надав альтернативного способу доставки.`);
    });
  }

  function resendLoginCode() {
    void act(async () => {
      const result = await api<{ delivery_method: string; next_delivery_method: string | null; resend_after_seconds: number | null }>(
        "/api/v1/settings/telegram/resend",
        { method: "POST", body: JSON.stringify({ challenge_id: challengeId }) },
        csrfToken,
      );
      setNextDeliveryMethod(result.next_delivery_method);
      setResendSeconds(result.resend_after_seconds ?? 0);
      setMessage(`Telegram повторно надіслав код: ${result.delivery_method === "sms" ? "SMS" : result.delivery_method === "call" ? "дзвінок" : result.delivery_method === "telegram_app" ? "повідомленням у Telegram" : "інший спосіб"}.`);
    });
  }

  function verifyLogin(event: React.FormEvent) {
    event.preventDefault();
    void act(async () => {
      const result = await api<{ status: string; phone_hint: string }>(
        "/api/v1/settings/telegram/verify",
        { method: "POST", body: JSON.stringify({
          challenge_id: challengeId,
          code: needsTwoFactor ? undefined : code,
          two_factor_password: needsTwoFactor ? twoFactorPassword : undefined,
        }) },
        csrfToken,
      );
      if (result.status === "needs_2fa") {
        setNeedsTwoFactor(true);
        setPhoneHint(result.phone_hint);
        setMessage("Введіть пароль двоетапної перевірки Telegram.");
        return;
      }
      setChallengeId("");
      setNextDeliveryMethod(null);
      setResendSeconds(0);
      setApiHash("");
      setTwoFactorPassword("");
      setNeedsTwoFactor(false);
      setMessage("Обліковий запис Telegram підключено.");
      await refreshStatus();
      await loadDialogs();
    });
  }

  async function loadDialogs() {
    const result = await api<{ dialogs: Dialog[] }>("/api/v1/settings/telegram/dialogs");
    setDialogs(result.dialogs);
      setMessage(`Доступно чатів Telegram: ${result.dialogs.length}.`);
  }

  function saveSource() {
    if (!selectedDialog) return;
    void act(async () => {
      await api(
        "/api/v1/settings/telegram/sources",
        { method: "POST", body: JSON.stringify({ chat_id: selectedDialog }) },
        csrfToken,
      );
      setSelectedDialog("");
      setMessage("Джерело Telegram додано. Імпорт історії почнеться під час першої перевірки.");
      await refreshStatus();
    });
  }

  function testSource(sourceId: number) {
    void act(async () => {
      const result = await api<{ recent_messages_found: number; latest_message_at: string | null }>(
        `/api/v1/settings/telegram/sources/${sourceId}/test`, { method: "POST", body: "{}" }, csrfToken,
      );
      setMessage(`Джерело доступне. Знайдено повідомлень: ${result.recent_messages_found}.`);
    });
  }

  function setPolling(source: TelegramSource, enabled: boolean) {
    void act(async () => {
      const interval = sourceIntervals[source.id] ?? source.poll_interval_minutes;
      await api(`/api/v1/settings/telegram/sources/${source.id}/polling`, { method: "PUT", body: JSON.stringify({ enabled, interval_minutes: interval }) }, csrfToken);
      await refreshStatus();
      setMessage(enabled ? `Опитування «${source.title}» увімкнено: кожні ${interval} хв.` : `Опитування «${source.title}» призупинено.`);
    });
  }

  function savePollInterval(source: TelegramSource) {
    void act(async () => {
      const interval = sourceIntervals[source.id] ?? source.poll_interval_minutes;
      await api(`/api/v1/settings/telegram/sources/${source.id}/polling`, {
        method: "PUT",
        body: JSON.stringify({ enabled: source.polling_enabled, interval_minutes: interval }),
      }, csrfToken);
      await refreshStatus();
      setMessage(`Інтервал для «${source.title}» збережено: кожні ${interval} хв.`);
    });
  }

  function pollNow(source: TelegramSource) {
    void act(async () => {
      await api(`/api/v1/poll/${source.id}`, { method: "POST", body: "{}" }, csrfToken);
      await refreshStatus();
      setMessage(`Перевірку «${source.title}» додано в чергу.`);
    });
  }

  async function removeSource(source: TelegramSource) {
    if (!(await askConfirmation({ title: "Припинити моніторинг?", message: `Чат «${source.title}» більше не перевірятиметься. Уже імпортовані чеки залишаться.`, confirmLabel: "Припинити", tone: "danger" }))) return;
    void act(async () => {
      await api(`/api/v1/settings/telegram/sources/${source.id}`, { method: "DELETE" }, csrfToken);
      await refreshStatus();
      setMessage(`Моніторинг «${source.title}» припинено.`);
    });
  }

  async function disconnect() {
    if (!(await askConfirmation({ title: "Від’єднати Telegram?", message: "Імпортовані чеки й повідомлення залишаться у робочому просторі.", confirmLabel: "Від’єднати", tone: "danger" }))) return;
    void act(async () => {
      await api("/api/v1/settings/telegram/connection", { method: "DELETE" }, csrfToken);
      setDialogs([]);
      setChallengeId("");
      await refreshStatus();
      setMessage("Обліковий запис Telegram від’єднано. Імпортовані дані збережено.");
    });
  }

  async function openReview(mediaId: number, inProjectModal = false) {
    setError("");
    setProjectReviewModal(inProjectModal);
    setReviewDetail(null);
    setReviewDraft(null);
    setImageZoom(1);
    try {
      const result = await api<ReviewDetail>(`/api/v1/receipts/${mediaId}`);
      setReviewDetail(result);
      setReviewDraft({
        payable_total: result.review.payable_total ?? "",
        currency: result.review.currency ?? "",
        receipt_date: result.review.receipt_date ?? "",
        document_type: result.review.document_type ?? "unknown",
        payment_mark: result.review.payment_mark ?? "unknown",
        project_id: result.review.project_id ? String(result.review.project_id) : "",
      });
      setDuplicateTargetId(result.possible_duplicate_matches.length === 1 ? String(result.possible_duplicate_matches[0].media_id) : "");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не вдалося завантажити дані чека.");
    }
  }

  async function openProject(projectId: number) {
    if (selectedProjectId === projectId) {
      setSelectedProjectId(null);
      setProjectReceipts([]);
      return;
    }
    setSelectedProjectId(projectId);
    setProjectReceipts([]);
    setProjectReceiptDateFrom("");
    setProjectReceiptDateTo("");
    setProjectReceiptDateBasis("message");
    setProjectReceiptLabel("");
    projectReceiptFiltersRef.current = { dateFrom: "", dateTo: "", dateBasis: "message", label: "" };
    setProjectLoading(true);
    try {
      const result = await api<{ receipts: ProjectReceipt[]; pagination: { has_more: boolean } }>(`/api/v1/projects/${projectId}/receipts?limit=100`);
      setProjectReceipts(result.receipts);
      setProjectHasMore(result.pagination.has_more);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не вдалося завантажити чеки проєкту.");
    } finally {
      setProjectLoading(false);
    }
  }

  async function refreshSelectedProjectReceipts() {
    if (selectedProjectId === null) return;
    const filters = projectReceiptFiltersRef.current;
    const params = new URLSearchParams({ limit: "100", date_basis: filters.dateBasis });
    if (filters.dateFrom) params.set("date_from", filters.dateFrom);
    if (filters.dateTo) params.set("date_to", filters.dateTo);
    if (filters.label) params.set("label", filters.label);
    const result = await api<{ receipts: ProjectReceipt[]; pagination: { has_more: boolean } }>(`/api/v1/projects/${selectedProjectId}/receipts?${params}`);
    setProjectReceipts(result.receipts);
    setProjectHasMore(result.pagination.has_more);
  }

  function applyProjectReceiptFilters(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (projectReceiptDateFrom && projectReceiptDateTo && projectReceiptDateFrom > projectReceiptDateTo) {
      setError(errorMessages.invalid_date_range);
      return;
    }
    projectReceiptFiltersRef.current = { dateFrom: projectReceiptDateFrom, dateTo: projectReceiptDateTo, dateBasis: projectReceiptDateBasis, label: projectReceiptLabel.trim() };
    setProjectReceipts([]);
    void act(refreshSelectedProjectReceipts);
  }

  function clearProjectReceiptFilters() {
    setProjectReceiptDateFrom("");
    setProjectReceiptDateTo("");
    setProjectReceiptDateBasis("message");
    setProjectReceiptLabel("");
    projectReceiptFiltersRef.current = { dateFrom: "", dateTo: "", dateBasis: "message", label: "" };
    setProjectReceipts([]);
    void act(refreshSelectedProjectReceipts);
  }

  async function deleteTextReceipt(textReceiptId: number, title: string) {
    if (!(await askConfirmation({ title: "Видалити текстовий чек?", message: `Чек «${title}» буде назавжди видалено. Цю дію не можна скасувати.`, confirmLabel: "Видалити", tone: "danger" }))) return;
    void act(async () => {
      await api(`/api/v1/text-receipts/${textReceiptId}`, { method: "DELETE" }, csrfToken);
      await Promise.all([refreshProjectData(), refreshProjectSummaries(), refreshSelectedProjectReceipts()]);
      setMessage("Текстовий чек видалено.");
    });
  }

  async function deleteUnassignedMedia(mediaId: number, title: string) {
    if (!(await askConfirmation({ title: "Видалити фото?", message: `Фото «${title}» і його локальний файл буде назавжди видалено.`, confirmLabel: "Видалити фото", tone: "danger" }))) return;
    void act(async () => {
      await api(`/api/v1/media/${mediaId}`, { method: "DELETE" }, csrfToken);
      await Promise.all([refreshProjectData(), refreshProjectSummaries(), refreshAlbums(), refreshReviewQueue()]);
      setMessage("Фото й локальний файл видалено.");
    });
  }

  async function deleteUnassignedTextMessage(item: UnassignedTextMessage) {
    if (!(await askConfirmation({ title: "Видалити повідомлення?", message: `Повідомлення №${item.message_id} буде видалено з робочого простору разом із локальним текстом.`, confirmLabel: "Видалити", tone: "danger" }))) return;
    void act(async () => {
      await api(`/api/v1/messages/${item.message_row_id}`, { method: "DELETE" }, csrfToken);
      await refreshProjectData();
      setMessage("Повідомлення видалено.");
    });
  }

  function rejectProjectReceipt(mediaId: number) {
    void act(async () => {
      await api(`/api/v1/receipts/${mediaId}/reject`, { method: "POST", body: "{}" }, csrfToken);
      await Promise.all([refreshReviewQueue(), refreshProjectData(), refreshProjectSummaries(), refreshSelectedProjectReceipts()]);
      setMessage("Чек відхилено.");
    });
  }

  async function archiveProject(projectId: number) {
    await api(`/api/v1/projects/${projectId}/archive`, { method: "POST", body: "{}" }, csrfToken);
    if (selectedProjectId === projectId) setSelectedProjectId(null);
    await Promise.all([refreshProjectData(), refreshProjectSummaries()]);
    setMessage("Проєкт переміщено в архів. Його чеки збережено.");
  }

  async function removeProject(projectId: number, projectName: string) {
    const confirmed = await askConfirmation({ title: "Видалити проєкт?", message: `Проєкт «${projectName}», усі його чеки та локальні зображення буде видалено. Цю дію не можна скасувати.`, confirmLabel: "Видалити проєкт", tone: "danger" });
    if (!confirmed) return;
    await act(async () => {
      const result = await api<{ project: { deleted_image_receipts: number; deleted_text_receipts: number; cleanup_failed_files: number; freed_bytes: number } }>(`/api/v1/projects/${projectId}`, { method: "DELETE" }, csrfToken);
      if (selectedProjectId === projectId) setSelectedProjectId(null);
      await Promise.all([refreshProjectData(), refreshProjectSummaries()]);
      const freedMiB = (result.project.freed_bytes / (1024 * 1024)).toFixed(1);
      setMessage(result.project.cleanup_failed_files > 0
        ? `Проєкт «${projectName}» і чеки видалено, але ${result.project.cleanup_failed_files} файлів не вдалося стерти. Перевірте журнали контейнера app.`
        : `Проєкт «${projectName}» і чеки видалено. Зі сховища прибрано ${result.project.deleted_files} зображень (${freedMiB} МБ).`);
    });
  }

  async function restoreProject(projectId: number) {
    await api(`/api/v1/projects/${projectId}/restore`, { method: "POST", body: "{}" }, csrfToken);
    await Promise.all([refreshProjectData(), refreshProjectSummaries()]);
    setMessage("Проєкт повернуто з архіву.");
  }

  async function loadMoreProjectReceipts() {
    if (selectedProjectId === null) return;
    setProjectLoadingMore(true);
    try {
      const filters = projectReceiptFiltersRef.current;
      const params = new URLSearchParams({ limit: "100", offset: String(projectReceipts.length), date_basis: filters.dateBasis });
      if (filters.dateFrom) params.set("date_from", filters.dateFrom);
      if (filters.dateTo) params.set("date_to", filters.dateTo);
      if (filters.label) params.set("label", filters.label);
      const result = await api<{ receipts: ProjectReceipt[]; pagination: { has_more: boolean } }>(`/api/v1/projects/${selectedProjectId}/receipts?${params}`);
      setProjectReceipts((current) => [...current, ...result.receipts]);
      setProjectHasMore(result.pagination.has_more);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не вдалося завантажити решту чеків проєкту.");
    } finally {
      setProjectLoadingMore(false);
    }
  }

  function reviewPayload() {
    if (!reviewDraft) return {};
    return {
      payable_total: reviewDraft.payable_total.trim() || null,
      currency: reviewDraft.currency.trim().toUpperCase() || null,
      receipt_date: reviewDraft.receipt_date || null,
      document_type: reviewDraft.document_type || "unknown",
      payment_mark: reviewDraft.payment_mark || "unknown",
      project_id: reviewDraft.project_id ? Number(reviewDraft.project_id) : null,
    };
  }

  function applyReviewResponse(result: ReviewDetail) {
    setReviewDetail(result);
    setReviewDraft({
      payable_total: result.review.payable_total ?? "", currency: result.review.currency ?? "",
      receipt_date: result.review.receipt_date ?? "", document_type: result.review.document_type ?? "unknown",
      payment_mark: result.review.payment_mark ?? "unknown",
      project_id: result.review.project_id ? String(result.review.project_id) : "",
    });
  }

  function saveReview() {
    if (!reviewDetail) return;
    void act(async () => {
      const result = await api<ReviewDetail>(`/api/v1/receipts/${reviewDetail.media_id}`, { method: "PATCH", body: JSON.stringify(reviewPayload()) }, csrfToken);
      applyReviewResponse(result);
      await Promise.all([refreshReviewQueue(), refreshProjectData(), refreshProjectSummaries(), refreshSelectedProjectReceipts()]);
      setMessage("Зміни до чека збережено. Початковий результат розпізнавання не змінено.");
    });
  }

  function reprocessReceipt() {
    if (!reviewDetail) return;
    void act(async () => {
      const result = await api<ReviewDetail>(`/api/v1/receipts/${reviewDetail.media_id}/reprocess`, { method: "POST", body: "{}" }, csrfToken);
      applyReviewResponse(result);
      await Promise.all([refreshExtractions(), refreshReviewQueue()]);
      setMessage("Чек повторно надіслано до AI на розпізнавання.");
    });
  }

  function confirmReview() {
    if (!reviewDetail) return;
    void act(async () => {
      const result = await api<ReviewDetail>(`/api/v1/receipts/${reviewDetail.media_id}/confirm`, { method: "POST", body: JSON.stringify(reviewPayload()) }, csrfToken);
      applyReviewResponse(result);
      await Promise.all([refreshReviewQueue(), refreshProjectData(), refreshProjectSummaries(), refreshSelectedProjectReceipts()]);
      setMessage("Чек підтверджено.");
    });
  }

  function receiptDecision(action: "reject" | "possible-duplicate") {
    if (!reviewDetail) return;
    void act(async () => {
      const result = await api<ReviewDetail>(`/api/v1/receipts/${reviewDetail.media_id}/${action}`, { method: "POST", body: "{}" }, csrfToken);
      applyReviewResponse(result);
      await Promise.all([refreshReviewQueue(), refreshProjectData(), refreshProjectSummaries(), refreshSelectedProjectReceipts()]);
      setMessage(action === "reject" ? "Чек відхилено." : "Чек позначено як можливий дублікат.");
    });
  }

  function resolveDuplicate(isDuplicate: boolean) {
    if (!reviewDetail) return;
    void act(async () => {
      const result = await api<ReviewDetail>(`/api/v1/receipts/${reviewDetail.media_id}/duplicate-resolution`, {
        method: "POST", body: JSON.stringify({ is_duplicate: isDuplicate, duplicate_of_media_id: duplicateTargetId ? Number(duplicateTargetId) : null }),
      }, csrfToken);
      applyReviewResponse(result);
      await refreshReviewQueue();
      await refreshProjectSummaries();
      setMessage(isDuplicate ? "Зв’язок між дублікатами збережено." : "Позначку дубліката знято.");
    });
  }

  const connected = status?.connection_state === "connected";
  const viewContent: Record<AppView, { eyebrow: string; title: string; description: string }> = {
    settings: { eyebrow: "Налаштування робочого простору", title: "Налаштування", description: "Підключіть Telegram і виберіть чат для моніторингу." },
    inbox: { eyebrow: "Імпорт Telegram", title: "Повідомлення", description: "Технічна історія імпортованих повідомлень Telegram." },
    projects: { eyebrow: "Облік витрат", title: "Проєкти", description: "Кількість чеків і сума витрат у гривнях за кожним проєктом." },
    review: { eyebrow: "Перевірка людиною", title: "Перевірка чеків", description: "Виправляйте розпізнані дані та фіксуйте рішення щодо чеків." },
    reports: { eyebrow: "Аналітика", title: "Звіти", description: "Витрати за вибраними проєктами та періодом." },
    export: { eyebrow: "Звіти", title: "Експорт проєктів", description: "Завантажте впорядкований Excel-звіт із підсумками та розпізнаними чеками." },
  };
  const visibleUnassigned = unassigned.filter((receipt) => `${receipt.label_candidate ?? ""} ${receipt.text ?? ""} ${receipt.label_evidence.map((item) => item.text ?? "").join(" ")} ${receipt.message_id}`.toLocaleLowerCase().includes(unassignedSearch.toLocaleLowerCase()));
  const visibleUnassignedMessages = unassignedMessages.filter((item) => `${item.text} ${item.message_id}`.toLocaleLowerCase().includes(unassignedSearch.toLocaleLowerCase()));
  const visibleReviewQueue = reviewQueue.filter((receipt) => {
    const matchesStatus = reviewStatusFilter === "all"
      || (reviewStatusFilter === "actionable" && ["pending", "possible_duplicate"].includes(receipt.status))
      || receipt.status === reviewStatusFilter;
    const searchable = `${receipt.chat_label ?? ""} ${receipt.source_text ?? ""} ${receipt.message_id} ${receipt.media_id} ${receipt.payable_total ?? ""}`.toLocaleLowerCase();
    return matchesStatus && searchable.includes(reviewSearch.toLocaleLowerCase());
  });
  const actionableReviewCount = reviewQueue.filter((receipt) => ["pending", "possible_duplicate"].includes(receipt.status)).length;
  const [projectProblemsOnly, setProjectProblemsOnly] = React.useState(false);
  const sortedProjectSummaries = projectSummaries.filter((summary) =>
    (!projectProblemsOnly || summary.amount_check_count > 0)
    && summary.project_name.toLocaleLowerCase("uk-UA").includes(projectSearch.trim().toLocaleLowerCase("uk-UA"))
  ).sort((left, right) => {
    if (projectSortOrder === "problems" && (left.amount_check_count > 0) !== (right.amount_check_count > 0)) return left.amount_check_count > 0 ? -1 : 1;
    const order = (left.created_at ?? "").localeCompare(right.created_at ?? "") || left.project_id - right.project_id;
    return projectSortOrder === "oldest" ? order : -order;
  });
  const projectPageCount = Math.max(1, Math.ceil(sortedProjectSummaries.length / projectPageSize));
  const visibleProjectSummaries = sortedProjectSummaries.slice((projectPage - 1) * projectPageSize, projectPage * projectPageSize);
  React.useEffect(() => {
    if (projectPage > projectPageCount) setProjectPage(projectPageCount);
  }, [projectPage, projectPageCount]);

  function downloadProjectExcel() {
    if (exportProjectIds.length === 0) return;
    if (exportFrom && exportTo && exportFrom > exportTo) { setError(errorMessages.invalid_date_range); return; }
    void act(async () => {
      const query = new URLSearchParams();
      exportProjectIds.forEach((id) => query.append("project_id", String(id)));
      if (exportFrom) query.set("date_from", exportFrom);
      if (exportTo) query.set("date_to", exportTo);
      const response = await fetch(`/api/v1/exports/projects.xlsx?${query}`, { credentials: "same-origin", cache: "no-store" });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(typeof payload.code === "string" ? errorMessages[payload.code] ?? "Не вдалося підготувати Excel-експорт." : "Не вдалося підготувати Excel-експорт.");
      }
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = "project-receipts.xlsx";
      link.click();
      URL.revokeObjectURL(url);
      setMessage("Excel-файл із вибраними проєктами завантажено.");
    });
  }

  const reviewDetailPanel = (
!reviewDetail || !reviewDraft ? <article className="panel review-empty"><div className="empty-callout">Оберіть зображення, щоб переглянути чек, розпізнані дані та повідомлення-джерело.</div></article> : <article className="panel review-detail">
            <div className="panel-heading"><div><p className="eyebrow">Чек №{reviewDetail.media_id}</p><h3>{reviewStateLabel(reviewDetail.review.status, reviewDetail.extraction_status, reviewDetail.review.payable_total, reviewDetail.review.currency, reviewDetail.review.confirmation_source)}</h3></div><span className={`state-tag ${reviewDetail.review.status === "confirmed" ? "good" : ""}`}>{reviewStateLabel(reviewDetail.review.status, reviewDetail.extraction_status, reviewDetail.review.payable_total, reviewDetail.review.currency, reviewDetail.review.confirmation_source)}</span></div>
            {reviewDetail.download_state === "downloaded" && <div className="receipt-image-viewer">
              <div className="receipt-image-controls" role="group" aria-label="Масштаб зображення чека">
                <button className="button button-secondary" type="button" aria-label="Зменшити чек" title="Зменшити" disabled={imageZoom <= 0.5} onClick={() => setImageZoom((zoom) => Math.max(0.5, zoom - 0.25))}>−</button>
                <span aria-live="polite">{Math.round(imageZoom * 100)}%</span>
                <button className="button button-secondary" type="button" aria-label="Збільшити чек" title="Збільшити" disabled={imageZoom >= 3} onClick={() => setImageZoom((zoom) => Math.min(3, zoom + 0.25))}>+</button>
                <button className="button button-secondary" type="button" disabled={imageZoom === 1} onClick={() => setImageZoom(1)}>100%</button>
              </div>
              <div className="receipt-image-viewport">
                <img className="receipt-image" style={{ width: `${imageZoom * 100}%` }} src={reviewDetail.image_url} alt={`Оригінал чека з повідомлення Telegram ${reviewDetail.message_id}`} />
              </div>
            </div>}
            {reviewDetail.exact_duplicate_of_media_id !== null && <div className="model-candidate">Точний дублікат зображення чека №{reviewDetail.exact_duplicate_of_media_id}. Зображення збережено, повторне розпізнавання не виконувалося. <button className="button button-secondary" onClick={() => void openReview(reviewDetail.exact_duplicate_of_media_id!, projectReviewModal)}>Відкрити оригінальний чек</button></div>}
            <div className="source-context"><strong>{reviewDetail.chat_title ?? `Чат Telegram ${reviewDetail.chat_id}`}</strong><span>Дата на чеку: {reviewDetail.review.receipt_date ?? reviewDetail.extraction.receipt_date ?? "не визначена"}</span><span>Дата повідомлення в Telegram: {localDate(reviewDetail.sent_at)} · №{reviewDetail.message_id}</span>{reviewDetail.sender_id && <span>Автор повідомлення: ID {reviewDetail.sender_id}</span>}<span>Файл: {reviewDetail.mime_type ?? "тип не визначено"} · {labelFor(reviewDetail.download_state)}</span>{reviewDetail.grouped_id && <span>Альбом {reviewDetail.grouped_id}</span>}{reviewDetail.source_text && <p>{reviewDetail.source_text}</p>}{reviewDetail.chat_label && <p>Підпис чату: {reviewDetail.chat_label} · {labelFor(reviewDetail.label_source)}</p>}{reviewDetail.label_evidence.map((item, index) => item.text && <small key={`${item.message_id}-${index}`}>Повідомлення-джерело {item.message_id}: {item.text}</small>)}</div>
            <div className="review-status-line"><span>Розпізнавання: {labelFor(reviewDetail.extraction_status)}</span>{reviewDetail.last_error_code && <span className="poll-error">Проблема: {errorMessages[reviewDetail.last_error_code] ?? "Помилка обробки"}</span>}</div>
            {reviewDetail.extraction.payable_total && !reviewDetail.review.currency && <p className="model-candidate">Суму розпізнано, але валюту не визначено. Для підсумків за проєктом потрібна валюта.</p>}
            {reviewDetail.extraction.model && <div className="extraction-provenance">Модель {reviewDetail.extraction.model} · версія запиту {reviewDetail.extraction.prompt_version} · SHA-256 зображення: {reviewDetail.image_sha256}</div>}
            {(reviewDetail.extraction.evidence_text || reviewDetail.extraction.printed_project_label) && <div className="model-output">{reviewDetail.extraction.evidence_text && <p>Дані з чека: {reviewDetail.extraction.evidence_text}</p>}{reviewDetail.extraction.printed_project_label && <p>Підпис проєкту на чеку: {reviewDetail.extraction.printed_project_label}</p>}</div>}
            {reviewStateLabel(reviewDetail.review.status, reviewDetail.extraction_status, reviewDetail.review.payable_total, reviewDetail.review.currency, reviewDetail.review.confirmation_source) === "Потрібно перевірити суму" && <div className="model-candidate"><p>Суму не вдалося надійно визначити. Можна попросити AI ще раз перевірити зображення.</p><button className="button button-secondary" type="button" onClick={reprocessReceipt} disabled={busy}>Надіслати до AI ще раз</button></div>}
            {reviewDetail.extraction.receipt_breakdown.length > 1 && <div className="model-output"><strong>Окремі чеки на фото ({reviewDetail.extraction.receipt_breakdown.length})</strong>{reviewDetail.extraction.receipt_breakdown.map((receipt, index) => <p key={index}>Чек {index + 1}: {receipt.payable_total && receipt.currency ? `${receipt.currency} ${receipt.payable_total}` : `суму не вдалося підтвердити${receipt.amount_candidate ? ` (кандидат: ${receipt.amount_candidate})` : ""}`} · {receipt.evidence_text}</p>)}{reviewDetail.extraction.payable_total && <p><strong>Сума разом: {reviewDetail.extraction.currency} {reviewDetail.extraction.payable_total}</strong></p>}</div>}
            <form className="review-form" onSubmit={(event) => { event.preventDefault(); saveReview(); }}>
              <label>Сума до сплати<input type="number" min="0" step="0.0001" value={reviewDraft.payable_total} onChange={(event) => setReviewDraft({ ...reviewDraft, payable_total: event.target.value })} placeholder="Суму не вказано" /></label>
              <label>Валюта<input value={reviewDraft.currency} onChange={(event) => setReviewDraft({ ...reviewDraft, currency: event.target.value.toUpperCase() })} maxLength={3} placeholder="UAH" /></label>
              <label>Дата чека<input type="date" lang="uk-UA" value={reviewDraft.receipt_date} onChange={(event) => setReviewDraft({ ...reviewDraft, receipt_date: event.target.value })} /></label>
              <label>Тип документа<select value={reviewDraft.document_type} onChange={(event) => setReviewDraft({ ...reviewDraft, document_type: event.target.value })}>{["receipt", "invoice", "order_confirmation", "other", "unknown"].map((value) => <option key={value} value={value}>{labelFor(value)}</option>)}</select></label>
              <label>Статус оплати<select value={reviewDraft.payment_mark} onChange={(event) => setReviewDraft({ ...reviewDraft, payment_mark: event.target.value })}>{["paid", "unpaid", "partial", "unknown"].map((value) => <option key={value} value={value}>{labelFor(value)}</option>)}</select></label>
              <label>Проєкт<select value={reviewDraft.project_id} onChange={(event) => setReviewDraft({ ...reviewDraft, project_id: event.target.value })}><option value="">Проєкт не вибрано</option>{projects.filter((project) => !project.is_archived).map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select></label>
              {reviewDetail.extraction.amount_candidate && <p className="model-candidate">Модель пропонує суму: {reviewDetail.extraction.amount_candidate} · тип суми {labelFor(reviewDetail.extraction.amount_role)} · впевненість {labelFor(reviewDetail.extraction.amount_confidence)}</p>}
              {reviewDetail.extraction.uncertainty_reason && <p className="model-candidate">Примітка моделі: {reviewDetail.extraction.uncertainty_reason}</p>}
              <div className="action-row review-actions"><button className="button button-secondary" type="submit" disabled={busy}>Зберегти виправлення</button><button className="button button-primary" type="button" onClick={confirmReview} disabled={busy}>Підтвердити чек</button><button className="button button-danger-quiet" type="button" onClick={() => receiptDecision("reject")} disabled={busy}>Відхилити</button><button className="button button-secondary" type="button" disabled={busy || !reviewDraft.project_id || reviewDraft.project_id === String(reviewDetail.review.project_id)} onClick={() => void act(async () => { const result = await api<ReviewDetail>(`/api/v1/receipts/${reviewDetail.media_id}`, { method: "PATCH", body: JSON.stringify({ project_id: Number(reviewDraft.project_id) }) }, csrfToken); applyReviewResponse(result); await Promise.all([refreshReviewQueue(), refreshProjectData(), refreshProjectSummaries(), refreshSelectedProjectReceipts()]); setMessage("Чек перенесено до вибраного проєкту."); })}>Перенести до проєкту</button><button className="button button-secondary" type="button" onClick={() => receiptDecision("possible-duplicate")} disabled={busy}>Позначити як можливий дублікат</button></div>
            </form>
            {reviewDetail.possible_duplicate_matches.length > 0 && <div className="duplicate-resolution">
              <h4>Можливі дублікати</h4>
              <p>Порівняйте зображення та виберіть чек для перевірки. Збіг суми й дати ще не означає, що це дублікат.</p>
              {reviewDetail.possible_duplicate_matches.map((match) => <div className="duplicate-candidate" key={match.match_id}>
                <label className="duplicate-choice"><input type="radio" name="duplicate-target" value={match.media_id} checked={duplicateTargetId === String(match.media_id)} onChange={() => setDuplicateTargetId(String(match.media_id))} /> <span><strong>Проєкт: {match.project_name ?? "не визначено"}</strong><br />Повідомлення {match.message_id} · {match.currency ?? ""} {match.payable_total ?? "суму не визначено"} · {localDate(match.sent_at)}</span></label>
                <div className="duplicate-comparison">
                  <figure><figcaption>Поточний чек · {reviewDetail.review.project_name ?? "проєкт не визначено"}</figcaption><a href={reviewDetail.image_url} target="_blank" rel="noreferrer"><img src={reviewDetail.image_url} alt="Поточний чек для порівняння" /></a></figure>
                  <figure><figcaption>Можливий дублікат · {match.project_name ?? "проєкт не визначено"}</figcaption><a href={`/api/v1/receipts/${match.media_id}/image`} target="_blank" rel="noreferrer"><img src={`/api/v1/receipts/${match.media_id}/image`} alt={`Можливий дублікат з повідомлення ${match.message_id}`} /></a></figure>
                </div>
              </div>)}
              <div className="action-row"><button className="button button-danger-quiet" onClick={() => resolveDuplicate(true)} disabled={busy || !duplicateTargetId}>Підтвердити дублікат</button><button className="button button-secondary" onClick={() => resolveDuplicate(false)} disabled={busy || !duplicateTargetId}>Не є дублікатом</button></div>
            </div>}
            {reviewDetail.review.status === "possible_duplicate" && reviewDetail.possible_duplicate_matches.length === 0 && <div className="duplicate-resolution"><p>Цей чек вручну позначено як можливий дублікат.</p><label>Дублікат чека<select value={duplicateTargetId} onChange={(event) => setDuplicateTargetId(event.target.value)}><option value="">Оберіть інше зображення</option>{reviewQueue.filter((item) => item.media_id !== reviewDetail.media_id).map((item) => <option key={item.media_id} value={item.media_id}>Зображення {item.media_id} · повідомлення {item.message_id}</option>)}</select></label><div className="action-row"><button className="button button-danger-quiet" onClick={() => resolveDuplicate(true)} disabled={busy || !duplicateTargetId}>Підтвердити дублікат</button><button className="button button-secondary" onClick={() => resolveDuplicate(false)} disabled={busy}>Зняти позначку</button></div></div>}
            <div className="review-history"><h4>Історія виправлень і рішень</h4>{reviewDetail.history.length === 0 ? <p>Змін від користувача ще немає.</p> : reviewDetail.history.map((event) => <details key={event.id}><summary>{labelFor(event.action)} · {event.reviewer_email === "automatic@receipt-inbox.local" ? "Автоматичне розпізнавання" : event.reviewer_email} · {localDate(event.created_at)}</summary><pre>{JSON.stringify({ До: localizedHistory(event.before), Після: localizedHistory(event.after) }, null, 2)}</pre></details>)}</div>
          </article>
  );

  return (
    <main className="shell">
      <a className="skip-link" href="#workspace-content">Перейти до основного вмісту</a>
      <header className="topbar">
        <div className="brand-mark" aria-hidden="true">R</div>
        <div><p className="eyebrow">Приватний робочий простір</p><h1>Вхідні чеки</h1></div>
        <div className="topbar-actions">
          <span className="secure-pill">Доступ захищено</span>
          <button className="settings-gear" type="button" aria-label="Відкрити налаштування" title="Налаштування" onClick={() => { window.history.pushState(null, "", "#settings"); setView("settings"); setProjectReviewModal(false); setError(""); }}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 8.25a3.75 3.75 0 1 0 0 7.5 3.75 3.75 0 0 0 0-7.5Z"/><path d="m19.4 13.5 1.1.86-1.1 1.9-1.33-.5a7.86 7.86 0 0 1-1.48.86l-.24 1.4h-2.2l-.25-1.4a7.86 7.86 0 0 1-1.48-.86l-1.32.5-1.1-1.9 1.1-.86a7.6 7.6 0 0 1 0-1.7l-1.1-.86 1.1-1.9 1.32.5a7.86 7.86 0 0 1 1.48-.86l.25-1.4h2.2l.24 1.4a7.86 7.86 0 0 1 1.48.86l1.33-.5 1.1 1.9-1.1.86a7.6 7.6 0 0 1 0 1.7Z"/></svg>
          </button>
        </div>
      </header>
      <nav className="primary-nav" aria-label="Головна навігація">
        {([ ["projects", "Проєкти"], ["review", "Перевірка"], ["export", "Експорт"], ["reports", "Звіти"] ] as Array<[AppView, string]>).map(([key, label]) => <button key={key} type="button" className={`nav-item ${view === key ? "active" : ""}`} aria-current={view === key ? "page" : undefined} onClick={() => { window.history.pushState(null, "", `#${key}`); setView(key); setProjectReviewModal(false); setError(""); }}>
          {label}{key === "review" && actionableReviewCount > 0 && <span className="nav-count">{actionableReviewCount}</span>}
        </button>)}
      </nav>
      <section className="page-heading">
        <div><p className="eyebrow">{viewContent[view].eyebrow}</p><h2>{viewContent[view].title}</h2><p>{viewContent[view].description}</p></div>
        {view === "projects" && <button className="button button-primary" onClick={() => setShowProjectCreate((current) => !current)}>{showProjectCreate ? "Закрити" : "Додати проєкт"}</button>}
        {view === "settings" && <div className={`connection-pill ${connected ? "is-connected" : ""}`}><span className="status-dot" />{connected ? "Telegram підключено" : status?.connection_state === "reauth_required" ? "Підключіть Telegram повторно" : "Telegram не підключено"}</div>}
      </section>
      {error && <div className="notice notice-error" role="alert">{error}</div>}
      {message && <div className="notice notice-success" role="status">{message}</div>}
      {initialLoading && <div className="loading-callout" role="status" aria-live="polite"><span className="loading-indicator" /> Завантаження даних…</div>}

      <div id="workspace-content" tabIndex={-1}>
      {view === "settings" && <>
      <section className="settings-grid">
        <article className="panel">
          <div className="panel-heading"><div><p className="eyebrow">Обліковий запис</p><h3>Підключення Telegram</h3></div><span className={`state-tag ${connected ? "good" : ""}`}>{connected ? "Підключено" : "Потрібне налаштування"}</span></div>
          {connected ? (
            <div className="connected-block">
              <div className="info-row"><span>Обліковий запис</span><strong>{status?.phone_hint ?? "Підключений обліковий запис"}</strong></div>
              <p className="helper">Підключений обліковий запис використовуватиметься лише для читання вибраного чату.</p>
              <button className="button button-danger-quiet" onClick={disconnect} disabled={busy}>Від’єднати Telegram</button>
            </div>
          ) : challengeId ? (
            <form onSubmit={verifyLogin} className="form-stack">
              <p className="helper">Введіть код, надісланий на номер {phoneHint}. Код можна використати один раз, він не зберігається.</p>
              {!needsTwoFactor ? <label>Код входу в Telegram<input autoComplete="one-time-code" inputMode="numeric" value={code} onChange={(e) => setCode(e.target.value)} required /></label> : <label>Пароль двоетапної перевірки<input type="password" autoComplete="current-password" value={twoFactorPassword} onChange={(e) => setTwoFactorPassword(e.target.value)} required /></label>}
              <button className="button button-primary" disabled={busy}>{busy ? "Перевірка…" : needsTwoFactor ? "Підтвердити пароль" : "Підтвердити код"}</button>
              {!needsTwoFactor && nextDeliveryMethod && <button className="button button-secondary" type="button" onClick={resendLoginCode} disabled={busy || resendSeconds > 0}>{resendSeconds > 0 ? `Повторний код через ${resendSeconds} с` : "Надіслати код іншим способом"}</button>}
              <button className="button button-secondary" type="button" onClick={() => { setChallengeId(""); setNextDeliveryMethod(null); setResendSeconds(0); setNeedsTwoFactor(false); setCode(""); setTwoFactorPassword(""); }}>Почати спочатку</button>
            </form>
          ) : (
            <form onSubmit={beginLogin} className="form-stack">
              <p className="helper">Візьміть API-дані Telegram на my.telegram.org. Сеанс облікового запису буде зашифровано перед збереженням.</p>
              <label>API ID Telegram<input inputMode="numeric" value={apiId} onChange={(e) => setApiId(e.target.value)} required /></label>
              <label>API hash Telegram<input type="password" autoComplete="off" value={apiHash} onChange={(e) => setApiHash(e.target.value)} required /></label>
              <label>Номер телефону<input type="tel" autoComplete="tel" placeholder="+380…" value={phone} onChange={(e) => setPhone(e.target.value)} required /></label>
              <button className="button button-primary" disabled={busy || !csrfToken}>{busy ? "Надсилання коду…" : "Надіслати код входу"}</button>
            </form>
          )}
        </article>

        <article className="panel source-panel">
          <div className="panel-heading"><div><p className="eyebrow">Джерела повідомлень</p><h3>Чати й канали</h3></div><span className={`state-tag ${status?.sources.length ? "good" : ""}`}>{status?.sources.length ?? 0} джерел</span></div>
          <p className="helper">Додайте один або кілька доступних чатів чи каналів. Для кожного джерела налаштовується окремий інтервал; обліковий запис Telegram спільний.</p>
          {!connected ? <div className="empty-callout">Підключіть Telegram, щоб переглянути доступні чати.</div> : <>
            <button className="button button-secondary" onClick={() => void act(loadDialogs)} disabled={busy}>{dialogs.length ? "Оновити список чатів" : "Завантажити список чатів"}</button>
            {dialogs.length > 0 && <>
              <div className="action-row"><label className="dialog-select">Оберіть чат або канал<select value={selectedDialog} onChange={(e) => setSelectedDialog(e.target.value)}><option value="">Оберіть чат або канал</option>{dialogs.filter((dialog) => !status?.sources.some((source) => source.chat_id === dialog.id)).map((dialog) => <option key={dialog.id} value={dialog.id}>{dialog.title} · {labelFor(dialog.type)}</option>)}</select></label><button className="button button-primary" onClick={saveSource} disabled={busy || !selectedDialog}>Додати джерело</button></div>
            </>}
            {status?.sources.length === 0 && <div className="empty-callout">Ще немає джерел для моніторингу.</div>}
            <div className="source-list">{status?.sources.map((source) => {
              const live = pollStatus?.sources.find((item) => item.id === source.id) ?? source;
              const interval = sourceIntervals[source.id] ?? source.poll_interval_minutes;
              const isBusy = live.poll_status === "running" || live.poll_status === "queued";
              return <div className="saved-source" key={source.id}>
                <span className="saved-label">{labelFor(source.chat_type)} · ID {source.chat_id}</span><strong>{source.title}</strong>
                <div className="action-row"><label className="dialog-select">Інтервал, хв<input type="number" min={5} max={1440} value={interval} onChange={(event) => setSourceIntervals((items) => ({ ...items, [source.id]: Number(event.target.value) }))} /></label><button className="button button-secondary" onClick={() => savePollInterval(source)} disabled={busy}>Зберегти інтервал</button></div>
                <div className="action-row"><button className="button button-secondary" onClick={() => testSource(source.id)} disabled={busy}>Перевірити доступ</button><button className="button button-primary" onClick={() => pollNow(source)} disabled={busy || isBusy}>Перевірити зараз</button><button className="button button-secondary" onClick={() => setPolling(source, !source.polling_enabled)} disabled={busy}>{source.polling_enabled ? "Призупинити" : "Увімкнути опитування"}</button><button className="button button-secondary" onClick={() => removeSource(source)} disabled={busy || isBusy}>Видалити джерело</button></div>
                <div className="poll-summary"><span>Стан: <strong>{labelFor(live.poll_status)}</strong></span>{live.last_successful_poll_at && <span>Остання перевірка: {localDate(live.last_successful_poll_at)}</span>}{live.next_poll_at && source.polling_enabled && <span>Наступна: {localDate(live.next_poll_at)}</span>}{live.last_poll_error_code && <span className="poll-error">{errorMessages[live.last_poll_error_code] ?? "Помилка обробки"}</span>}</div>
              </div>;
            })}</div>
          </>}
        </article>
      </section>
      <section className="provider-settings panel">
        <div className="panel-heading"><div><p className="eyebrow">Розпізнавання чеків</p><h3>Сервіс OpenAI</h3></div><span className={`state-tag ${providerStatus?.configured ? "good" : ""}`}>{providerStatus?.configured ? "Налаштовано на сервері" : "Не налаштовано на сервері"}</span></div>
        <p className="helper">Модель і API-ключ задаються лише у файлі `.env` на сервері та використовуються фоновим обробником. Їх не можна переглянути або змінити в браузері.</p>
        <div className="usage-section">
          <div className="album-section-heading"><div><h4>Використання токенів</h4><p>Історія запитів до OpenAI за всіма моделями, з орієнтовною вартістю в доларах США.</p></div><button className="button button-secondary" onClick={() => refreshAction(refreshOpenAIUsage)} disabled={busy}>{busy ? "Оновлення…" : "Оновити"}</button></div>
          {!openAIUsage?.totals.length ? <p className="helper">Використання з’явиться після наступного запиту до OpenAI.</p> : <div className="usage-table-wrap"><table className="usage-table"><thead><tr><th>Модель</th><th>Запити</th><th>Вхідні токени</th><th>З них кешовані</th><th>Вихідні токени</th><th>Орієнтовна вартість</th></tr></thead><tbody>{openAIUsage.totals.map((item) => <tr key={item.model}><td>{item.model}</td><td>{item.calls}</td><td>{item.input_tokens.toLocaleString("uk-UA")}</td><td>{item.cached_input_tokens.toLocaleString("uk-UA")}</td><td>{item.output_tokens.toLocaleString("uk-UA")}</td><td>{item.cost_usd === null ? "Ціну не налаштовано" : `$${item.cost_usd.toFixed(4)} USD`}</td></tr>)}</tbody></table></div>}
          {openAIUsage?.daily.length ? <details className="usage-history"><summary>Історія за днями (останні 90 днів)</summary><div className="usage-table-wrap"><table className="usage-table"><thead><tr><th>Дата</th><th>Модель</th><th>Вхідні токени</th><th>Вихідні токени</th><th>Вартість</th></tr></thead><tbody>{openAIUsage.daily.map((item) => <tr key={`${item.day}-${item.model}`}><td>{item.day}</td><td>{item.model}</td><td>{item.input_tokens.toLocaleString("uk-UA")}</td><td>{item.output_tokens.toLocaleString("uk-UA")}</td><td>{item.cost_usd === null ? "—" : `$${item.cost_usd.toFixed(4)}`}</td></tr>)}</tbody></table></div></details> : null}
          <p className="helper small-helper">Вартість розрахована за чинними тарифами API для відомої моделі. Суми в USD; невідомі моделі показують токени без вартості.</p>
        </div>
      </section>
      </>}
      {view === "inbox" && <section className="album-section">
        <div className="album-section-heading"><div><p className="eyebrow">Імпортовані повідомлення Telegram</p><h2>Останні чеки</h2><p>Фото з одного альбому Telegram згруповані разом. Кожне зображення є окремим документом.</p></div><button className="button button-secondary" disabled={busy} onClick={() => refreshAction(refreshAlbums)}>{busy ? "Оновлення…" : "Оновити"}</button></div>
        {albums.length === 0 ? <div className="empty-callout">Імпортованих повідомлень із чеками ще немає. Перевірте джерело, щоб завантажити нові повідомлення.</div> : <div className="album-list">{albums.map((album) => <article className="album-card" key={album.id}>
          <div className="album-card-heading"><div><span className="saved-label">{album.grouped_id ? "Фотоальбом Telegram" : "Повідомлення з чеком"} · {quantity(album.messages.reduce((count, item) => count + item.media.length, 0), "зображення", "зображення", "зображень")}</span><h3>{album.label_candidate ?? (album.association_status === "needs_review" ? "Потрібно перевірити текст" : "Немає текстового підпису")}</h3></div><span className={`state-tag ${album.association_status === "resolved" ? "good" : ""}`}>{labelFor(album.association_status)}</span></div>
          {album.label_evidence.length > 0 && <div className="album-evidence"><strong>Текст із повідомлень</strong>{album.label_evidence.map((item, index) => <p key={`${item.message_id ?? "evidence"}-${index}`}>{item.text ?? "Поруч є інший альбом"}{item.message_id ? ` · повідомлення ${item.message_id}` : ""}</p>)}</div>}
          <div className="album-messages">{album.messages.map((item) => <div className="album-message" key={item.row_id}><div className="album-message-meta"><strong>Повідомлення {item.message_id}{item.sender_id ? ` · Автор ID ${item.sender_id}` : ""}</strong><time>{localDate(item.sent_at)}</time></div>{item.text && <p>{item.text}</p>}{item.media.map((media, index) => <div className="document-candidate" key={media.id}><strong>Зображення {index + 1}</strong><span>{media.mime_type ?? "Зображення"} · {labelFor(media.download_state)}{media.size_bytes ? ` · ${Math.round(media.size_bytes / 1024)} КБ` : ""}</span></div>)}</div>)}</div>
        </article>)}</div>}
      </section>}
      {view === "projects" && <>
      {showProjectCreate && <form className="project-create-inline" onSubmit={(event) => { event.preventDefault(); void act(async () => { await api("/api/v1/projects", { method: "POST", body: JSON.stringify({ name: newProjectName }) }, csrfToken); setNewProjectName(""); setShowProjectCreate(false); await refreshProjectData(); setMessage("Проєкт додано."); }); }}>
        <label htmlFor="new-project-name">Назва нового проєкту</label><div><input id="new-project-name" placeholder="Наприклад, Котедж Стрийська" value={newProjectName} onChange={(event) => setNewProjectName(event.target.value)} maxLength={120} autoFocus /><button className="button button-primary" disabled={busy || !newProjectName.trim()}>Додати</button></div>
      </form>}
      <section className="project-totals-section">
        <div className="album-section-heading"><div><p className="eyebrow">Підсумок</p><h2>Витрати за проєктами</h2><p>У підсумок входять чеки з розпізнаною сумою. Валюта — гривня.</p></div><button className="button button-secondary" disabled={busy} onClick={() => refreshAction(refreshProjectSummaries)}>{busy ? "Оновлення…" : "Оновити"}</button></div>
        <div className="project-list-controls"><label className="project-search">Пошук проєкту<input type="search" placeholder="Назва проєкту" value={projectSearch} onChange={(event) => { setProjectSearch(event.target.value); setProjectPage(1); }} /></label><label>Сортування<select value={projectSortOrder} onChange={(event) => { setProjectSortOrder(event.target.value as "newest" | "oldest" | "problems"); setProjectPage(1); }}><option value="newest">Спочатку нові</option><option value="oldest">Спочатку старі</option><option value="problems">Спочатку потребують перевірки</option></select></label><label>Статус чеків<select value={projectProblemsOnly ? "problems" : "all"} onChange={(event) => { setProjectProblemsOnly(event.target.value === "problems"); setProjectPage(1); }}><option value="all">Усі проєкти</option><option value="problems">Потребують перевірки суми</option></select></label><label>Проєктів на сторінці<select value={projectPageSize} onChange={(event) => { setProjectPageSize(Number(event.target.value)); setProjectPage(1); }}>{[10, 15, 20].map((size) => <option key={size} value={size}>{size}</option>)}</select></label></div>
        {projectSummaries.length === 0 ? <div className="empty-callout">Ще немає проєктів із чеками чи надходженнями.</div> : sortedProjectSummaries.length === 0 ? <div className="empty-callout">За вибраними умовами проєктів не знайдено.</div> : <div className="project-summary-grid">{visibleProjectSummaries.map((summary) => {
          const receiptsCount = Object.values(summary.counts).reduce((total, count) => total + count, 0);
          const totalUAH = summary.totals_by_currency.filter((item) => item.currency === "UAH").reduce((total, item) => total + Number(item.confirmed_paid) + Number(item.payment_unverified), 0);
          const receivedUAH = summary.received_from_client_by_currency.filter((item) => item.currency === "UAH").reduce((total, item) => total + Number(item.total), 0);
          const paymentCount = summary.received_from_client_by_currency.reduce((total, item) => total + item.payment_count, 0);
          return <article className={`project-summary-card${selectedProjectId === summary.project_id ? " is-expanded" : ""}`} key={summary.project_id}>
          <div className="project-summary-title">
            {renamingProjectId === summary.project_id ? <form className="project-rename" onSubmit={(event) => { event.preventDefault(); void act(async () => { await api(`/api/v1/projects/${summary.project_id}`, { method: "PATCH", body: JSON.stringify({ name: renamingProjectName.trim() }) }, csrfToken); setRenamingProjectId(null); await Promise.all([refreshProjectData(), refreshProjectSummaries()]); setMessage("Назву проєкту змінено."); }); }}>
              <label htmlFor={`project-name-${summary.project_id}`}>Назва проєкту</label>
              <div><input id={`project-name-${summary.project_id}`} value={renamingProjectName} onChange={(event) => setRenamingProjectName(event.target.value)} maxLength={120} autoFocus /><button className="button button-primary" type="submit" disabled={busy || !renamingProjectName.trim()}>Зберегти</button><button className="button button-secondary" type="button" disabled={busy} onClick={() => setRenamingProjectId(null)}>Скасувати</button></div>
            </form> : <div className="project-title-row"><h3>{summary.project_name}</h3><button className="project-rename-button" type="button" disabled={busy} aria-label={`Редагувати назву проєкту ${summary.project_name}`} onClick={() => { setRenamingProjectId(summary.project_id); setRenamingProjectName(summary.project_name); }}>Редагувати</button></div>}
            <small>Створено: {summary.created_at ? localDate(summary.created_at) : "дата невідома"}</small>
          </div>
          <button className="project-summary-open" type="button" aria-expanded={selectedProjectId === summary.project_id} onClick={() => void openProject(summary.project_id)}><strong>{quantity(receiptsCount, "чек", "чеки", "чеків")}</strong>{paymentCount > 0 && <strong>{paymentCount} {quantity(paymentCount, "надходження", "надходження", "надходжень")}</strong>}<span>Витрати: {formatUAH(totalUAH)}</span>{receivedUAH > 0 && <span>Отримано від клієнта: {formatUAH(receivedUAH)}</span>}<small>{selectedProjectId === summary.project_id ? "Згорнути записи ↑" : "Переглянути записи ↓"}</small></button>
          {summary.amount_check_count > 0 && <div className="project-review-warning" role="status"><span>⚠ {quantity(summary.amount_check_count, "чек потребує перевірки суми", "чеки потребують перевірки суми", "чеків потребують перевірки суми")}</span><button type="button" onClick={() => { if (selectedProjectId !== summary.project_id) void openProject(summary.project_id); }}>Переглянути</button></div>}
          {selectedProjectId === summary.project_id && <div className="project-accordion" aria-label={`Чеки та надходження проєкту ${summary.project_name}`}>
            <div className="project-accordion-heading"><strong>Чеки та надходження проєкту</strong><div className="action-row"><button className="button button-secondary" type="button" onClick={() => void openProject(summary.project_id)}>Закрити проєкт ↑</button><button className="button button-secondary" onClick={() => void act(() => archiveProject(summary.project_id))} disabled={busy}>Архівувати проєкт</button><button className="button button-danger-quiet" onClick={() => void removeProject(summary.project_id, summary.project_name)} disabled={busy}>Видалити проєкт</button></div></div>
            <form className="project-receipt-filters" onSubmit={applyProjectReceiptFilters}>
              <label>Фільтрувати за<select value={projectReceiptDateBasis} onChange={(event) => setProjectReceiptDateBasis(event.target.value as "message" | "receipt")}><option value="message">Датою повідомлення</option><option value="receipt">Датою на чеку</option></select></label>
              <label>Від<input type="date" lang="uk-UA" value={projectReceiptDateFrom} onChange={(event) => setProjectReceiptDateFrom(event.target.value)} /></label>
              <label>До<input type="date" lang="uk-UA" value={projectReceiptDateTo} onChange={(event) => setProjectReceiptDateTo(event.target.value)} /></label>
              <label>Лейбл<input type="text" value={projectReceiptLabel} onChange={(event) => setProjectReceiptLabel(event.target.value)} placeholder="Наприклад, реклама" maxLength={120} /></label>
              <div className="action-row"><button className="button button-primary" disabled={busy || projectLoading}>Застосувати</button><button className="button button-secondary" type="button" disabled={busy || projectLoading} onClick={clearProjectReceiptFilters}>Очистити</button></div>
              <small>{projectReceiptDateBasis === "message" ? "Використовується дата публікації повідомлення в Telegram." : "Використовується дата, розпізнана на чеку або виправлена вручну."}</small>
            </form>
            {projectLoading ? <div className="loading-callout" role="status"><span className="loading-indicator" /> Завантаження записів…</div> : projectReceipts.length === 0 ? <div className="empty-callout">{projectReceiptFiltersRef.current.dateFrom || projectReceiptFiltersRef.current.dateTo || projectReceiptFiltersRef.current.label ? "За вибраними фільтрами записів немає." : "У цьому проєкті ще немає чеків або надходжень."}</div> : <div className="project-receipt-list">{projectReceipts.map((receipt, index) => {
              const isClientPayment = receipt.source_type === "client_payment";
              const title = isClientPayment
                ? `${receipt.payment_kind === "advance" ? "Отримано від клієнта · аванс" : "Отримано від клієнта"} · ${formatUAH(receipt.payable_total ?? "0")}`
                : `Чек №${index + 1} · ${receipt.payable_total ? formatUAH(receipt.payable_total) : "Суму ще не визначено"}`;
              const receiptKey = isClientPayment ? `payment-${receipt.client_payment_id}` : receipt.source_type === "image" ? `image-${receipt.media_id}` : `text-${receipt.text_receipt_id}`;
              return <article className="project-receipt-row" key={receiptKey}>
                <div className="project-receipt-copy">
                  <strong>{title}</strong>
                  {receipt.labels.length > 0 && <div className="receipt-labels" aria-label="Лейбли чека">{receipt.labels.map((label, labelIndex) => <span className="receipt-label" key={`${label}-${labelIndex}`}>{label}<button type="button" disabled={busy} title="Змінити лейбл у цьому записі" aria-label={`Змінити лейбл ${label}`} onClick={() => { setLabelEditingKey(receiptKey); setEditingOriginalReceiptLabel(label); setNewReceiptLabel(label); }}>✎</button><button type="button" disabled={busy} title="Прибрати лейбл із цього запису" aria-label={`Прибрати лейбл ${label}`} onClick={() => {
                    const receiptId = receipt.media_id ?? receipt.text_receipt_id ?? receipt.client_payment_id;
                    if (receiptId === null || !window.confirm(`Прибрати лейбл «${label}» з цього запису?`)) return;
                    void act(async () => {
                      await api(`/api/v1/project-receipts/${receipt.source_type}/${receiptId}/labels`, { method: "PATCH", body: JSON.stringify({ label, replacement: null }) }, csrfToken);
                      setLabelEditingKey(null); setEditingOriginalReceiptLabel(null); setNewReceiptLabel("");
                      await refreshSelectedProjectReceipts(); setMessage("Лейбл прибрано з цього запису.");
                    });
                  }}>×</button></span>)}</div>}
                  {isClientPayment ? <span className="state-tag good">Надходження підтверджено</span> : <span className={`state-tag ${receipt.status === "confirmed" ? "good" : ""}`}>{reviewStateLabel(receipt.status, receipt.extraction_status, receipt.payable_total, receipt.currency)}</span>}
                  <small>{isClientPayment ? "Дата надходження" : "Дата на чеку"}: {receipt.receipt_date ?? "не визначена"}</small>
                  {!isClientPayment && receipt.receipt_breakdown.length > 1 && <div className="project-subreceipts"><strong>Підчеки цього чека ({receipt.receipt_breakdown.length})</strong>{receipt.receipt_breakdown.map((subreceipt, subIndex) => <span key={subIndex}>Підчек {subIndex + 1}: {subreceipt.payable_total ? `${subreceipt.currency ?? receipt.currency ?? "UAH"} ${subreceipt.payable_total}` : subreceipt.amount_candidate ? `потрібно перевірити суму ${subreceipt.amount_candidate}` : "суму не визначено"}</span>)}</div>}
                  <small>Повідомлення {receipt.message_id} · {localDate(receipt.sent_at)}{receipt.sender_id ? ` · Автор ID ${receipt.sender_id}` : ""}</small>
                  {(receipt.source_type === "text" || isClientPayment) && receipt.source_text && <span>Текст Telegram: {receipt.source_text}</span>}
                </div>
                <div className="project-receipt-actions">
                  {labelEditingKey === receiptKey ? <form className="receipt-label-entry" onSubmit={(event) => {
                    event.preventDefault();
                    const receiptId = receipt.media_id ?? receipt.text_receipt_id ?? receipt.client_payment_id;
                    const label = newReceiptLabel.trim();
                    if (receiptId === null || !label) return;
                    void act(async () => {
                      await api(`/api/v1/project-receipts/${receipt.source_type}/${receiptId}/labels`, editingOriginalReceiptLabel === null
                        ? { method: "POST", body: JSON.stringify({ label }) }
                        : { method: "PATCH", body: JSON.stringify({ label: editingOriginalReceiptLabel, replacement: label }) }, csrfToken);
                      setLabelEditingKey(null); setEditingOriginalReceiptLabel(null); setNewReceiptLabel("");
                      await refreshSelectedProjectReceipts();
                      setMessage(editingOriginalReceiptLabel === null ? "Лейбл додано." : "Лейбл змінено для цього запису.");
                    });
                  }}><label>{editingOriginalReceiptLabel === null ? "Новий лейбл" : "Змінити лейбл"}<input value={newReceiptLabel} onChange={(event) => setNewReceiptLabel(event.target.value)} maxLength={80} placeholder="Наприклад, матеріали" autoFocus /></label><button className="button button-primary" type="submit" disabled={busy || !newReceiptLabel.trim()}>Зберегти</button><button className="button button-secondary" type="button" onClick={() => { setLabelEditingKey(null); setEditingOriginalReceiptLabel(null); setNewReceiptLabel(""); }}>Скасувати</button></form> : <button className="button button-secondary" type="button" onClick={() => { setLabelEditingKey(receiptKey); setEditingOriginalReceiptLabel(null); setNewReceiptLabel(""); }}>Додати лейбл</button>}
                  {receipt.source_type === "image" && receipt.media_id !== null && <>
                    <div className="receipt-reassign">
                      <label htmlFor={`reassign-image-${receipt.media_id}`}>Перенести до проєкту
                        <select id={`reassign-image-${receipt.media_id}`} value={imageReceiptAssignments[receipt.media_id] ?? String(selectedProjectId)} onChange={(event) => setImageReceiptAssignments((current) => ({ ...current, [receipt.media_id!]: event.target.value }))}>
                          <option value="">Оберіть проєкт</option>{projects.filter((project) => !project.is_archived).map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
                        </select>
                      </label>
                      <button className="button button-secondary" disabled={busy || !imageReceiptAssignments[receipt.media_id] || imageReceiptAssignments[receipt.media_id] === String(selectedProjectId)} onClick={() => void act(async () => {
                        await api(`/api/v1/receipts/${receipt.media_id}`, { method: "PATCH", body: JSON.stringify({ project_id: Number(imageReceiptAssignments[receipt.media_id!]) }) }, csrfToken);
                        await Promise.all([refreshReviewQueue(), refreshProjectData(), refreshProjectSummaries(), refreshSelectedProjectReceipts()]);
                        setImageReceiptAssignments((current) => { const next = { ...current }; delete next[receipt.media_id!]; return next; });
                        setMessage("Чек перенесено до іншого проєкту.");
                      })}>Перенести</button>
                    </div>
                    <button className="button button-secondary" onClick={() => void openReview(receipt.media_id!, true)}>Перевірити чек</button>
                    {receipt.status !== "rejected" && <button className="button button-danger-quiet" disabled={busy} onClick={() => rejectProjectReceipt(receipt.media_id!)}>Відхилити</button>}
                  </>}
                  {receipt.source_type === "text" && receipt.text_receipt_id !== null && <>
                    <div className="receipt-reassign">
                      <label htmlFor={`reassign-text-${receipt.text_receipt_id}`}>Перенести до проєкту
                        <select id={`reassign-text-${receipt.text_receipt_id}`} value={textReceiptAssignments[receipt.text_receipt_id] ?? String(selectedProjectId)} onChange={(event) => setTextReceiptAssignments((current) => ({ ...current, [receipt.text_receipt_id!]: event.target.value }))}>
                          <option value="">Оберіть проєкт</option>{projects.filter((project) => !project.is_archived).map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
                        </select>
                      </label>
                      <button className="button button-secondary" disabled={busy || !textReceiptAssignments[receipt.text_receipt_id] || textReceiptAssignments[receipt.text_receipt_id] === String(selectedProjectId)} onClick={() => void act(async () => {
                        const targetProjectId = Number(textReceiptAssignments[receipt.text_receipt_id!]);
                        await api(`/api/v1/text-receipts/${receipt.text_receipt_id}/project`, { method: "PUT", body: JSON.stringify({ project_id: targetProjectId }) }, csrfToken);
                        await Promise.all([refreshProjectData(), refreshProjectSummaries(), refreshSelectedProjectReceipts()]);
                        setTextReceiptAssignments((current) => { const next = { ...current }; delete next[receipt.text_receipt_id!]; return next; });
                        setMessage("Текстовий чек перенесено до іншого проєкту.");
                      })}>Перенести</button>
                    </div>
                    <button className="button button-danger-quiet" disabled={busy} onClick={() => deleteTextReceipt(receipt.text_receipt_id!, title)}>Видалити</button>
                  </>}
                  {isClientPayment && receipt.client_payment_id !== null && <>
                    <div className="receipt-reassign"><label htmlFor={`reassign-payment-${receipt.client_payment_id}`}>Перенести до проєкту<select id={`reassign-payment-${receipt.client_payment_id}`} value={clientPaymentAssignments[receipt.client_payment_id] ?? String(selectedProjectId)} onChange={(event) => setClientPaymentAssignments((current) => ({ ...current, [receipt.client_payment_id!]: event.target.value }))}><option value="">Оберіть проєкт</option>{projects.filter((project) => !project.is_archived).map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select></label><button className="button button-secondary" disabled={busy || !clientPaymentAssignments[receipt.client_payment_id] || clientPaymentAssignments[receipt.client_payment_id] === String(selectedProjectId)} onClick={() => void act(async () => { await api(`/api/v1/client-payments/${receipt.client_payment_id}/project`, { method: "PUT", body: JSON.stringify({ project_id: Number(clientPaymentAssignments[receipt.client_payment_id!]) }) }, csrfToken); await Promise.all([refreshProjectData(), refreshProjectSummaries(), refreshSelectedProjectReceipts()]); setClientPaymentAssignments((current) => { const next = { ...current }; delete next[receipt.client_payment_id!]; return next; }); setMessage("Надходження перенесено до іншого проєкту."); })}>Перенести</button></div>
                    <button className="button button-danger-quiet" disabled={busy} onClick={() => void act(async () => { await api(`/api/v1/client-payments/${receipt.client_payment_id}`, { method: "DELETE" }, csrfToken); await Promise.all([refreshProjectData(), refreshProjectSummaries(), refreshSelectedProjectReceipts()]); setMessage("Надходження видалено."); })}>Видалити</button>
                  </>}
                </div>
              </article>;
            })}</div>}
            {!projectLoading && projectReceipts.length > 0 && <><p className="project-receipt-total">Разом витрат за проєктом: {formatUAH(totalUAH)}</p>{receivedUAH > 0 && <p className="project-receipt-total">Отримано від клієнта за проєктом: {formatUAH(receivedUAH)}</p>}</>}
            {projectHasMore && <button className="button button-secondary load-more" disabled={busy || projectLoadingMore} onClick={() => void loadMoreProjectReceipts()}>{projectLoadingMore ? "Завантаження…" : "Завантажити ще записи"}</button>}
          </div>}
        </article>})}</div>}
        {projectPageCount > 1 && <nav className="pagination-controls" aria-label="Сторінки проєктів"><button className="button button-secondary" disabled={projectPage <= 1} onClick={() => setProjectPage((page) => page - 1)}>Попередня</button><span>Сторінка {projectPage} з {projectPageCount} · {sortedProjectSummaries.length} проєктів</span><button className="button button-secondary" disabled={projectPage >= projectPageCount} onClick={() => setProjectPage((page) => page + 1)}>Наступна</button></nav>}
      </section>
      <section className="projects-section">
        <div className="album-section-heading"><div><p className="eyebrow">Організація</p><h2>Проєкти</h2><p>Керуйте проєктами та призначайте непризначені чеки й повідомлення.</p></div><button className="button button-secondary" disabled={busy} onClick={() => refreshAction(refreshProjectData)}>{busy ? "Оновлення…" : "Оновити"}</button></div>
        <div className="project-workspace">
          <article className="panel project-panel">
            <div className="panel-heading"><div><p className="eyebrow">Черга призначення</p><h3>Непризначені чеки й повідомлення</h3></div><span className="state-tag">{unassigned.length + unassignedMessages.length} записів</span></div>
            <p className="helper">Підпис, прикріплений до фото чи альбому в Telegram, має пріоритет для визначення проєкту. Текст на самому чеку не використовується для автоматичного призначення; інші повідомлення поруч показані лише як контекст. Окрема черга нижче — це текстові повідомлення без фото. Видалення проєкту назавжди стирає його чеки та локальні файли зображень.</p>
            <label className="search-field">Пошук непризначених записів<input type="search" value={unassignedSearch} onChange={(event) => setUnassignedSearch(event.target.value)} placeholder="Текст, проєкт або номер повідомлення" /></label>
            {unassigned.length === 0 && unassignedMessages.length === 0 ? <div className="empty-callout">Немає непризначених фото чи текстових повідомлень.</div> : <>
            {unassigned.length > 0 && visibleUnassigned.length === 0 && <div className="empty-callout">Непризначених зображень за цим запитом немає.</div>}
            {visibleUnassigned.length > 0 && <div className="unassigned-list">{visibleUnassigned.map((receipt) => {
              const needsReview = receipt.association_status === "needs_review";
              const sourceTitle = status?.sources.find((source) => source.chat_id === receipt.chat_id)?.title ?? `Чат ${receipt.chat_id}`;
              return <div className="unassigned-item" key={receipt.media_id}>
                <div className="unassigned-media-context">
                  <strong>{receipt.label_candidate ?? (needsReview ? "Фото без визначеного підпису" : receipt.text ?? "Фото без проєкту")}</strong>
                  <span>{sourceTitle} · Повідомлення {receipt.message_id} · {localDate(receipt.sent_at)}{receipt.sender_id ? ` · Автор ID ${receipt.sender_id}` : ""} · {labelFor(receipt.download_state)}{receipt.grouped_id ? ` · Альбом ${receipt.grouped_id}` : ""}</span>
                  {receipt.text && <p className="unassigned-message-text">Текст у повідомленні з фото: {receipt.text}</p>}
                  {needsReview && <div className="label-evidence">
                    <strong>Чому потрібна перевірка</strong>
                    {receipt.label_evidence.length === 0 ? <p>Не вдалося надійно пов’язати фото з текстом у чаті.</p> : receipt.label_evidence.map((evidence, index) => evidence.text
                      ? <p key={`${evidence.message_id ?? "evidence"}-${index}`}><span>{evidence.kind === "album_caption" ? "Підпис до фото" : "Повідомлення поруч"}{evidence.message_id ? ` · №${evidence.message_id}` : ""}:</span> {evidence.text}</p>
                      : <p key={`competing-${index}`}>Поруч знайдено інше фото або альбом, тому підпис не можна визначити однозначно.</p>)}
                  </div>}
                </div>
                {needsReview && <span className="review-flag">Потрібно вибрати проєкт вручну</span>}
                <div className="assign-row"><button className="button button-secondary" type="button" onClick={() => void openReview(receipt.media_id, true)}>Переглянути фото</button><select aria-label={`Призначити зображення ${receipt.media_id}`} value={assignments[receipt.media_id] ?? ""} onChange={(event) => setAssignments((current) => ({ ...current, [receipt.media_id]: event.target.value }))}><option value="">Оберіть проєкт</option>{projects.filter((project) => !project.is_archived).map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select><button className="button button-primary" disabled={busy || !assignments[receipt.media_id]} onClick={() => void act(async () => { await api(`/api/v1/media/${receipt.media_id}/project`, { method: "PUT", body: JSON.stringify({ project_id: Number(assignments[receipt.media_id]) }) }, csrfToken); await refreshProjectData(); await refreshProjectSummaries(); })}>Призначити</button><button className="button button-danger-quiet" disabled={busy} onClick={() => deleteUnassignedMedia(receipt.media_id, receipt.label_candidate ?? `повідомлення ${receipt.message_id}`)}>Видалити</button></div>
              </div>;
            })}</div>}
            {unassignedHasMore && <button className="button button-secondary load-more" disabled={busy} onClick={() => void act(loadMoreUnassigned)}>Завантажити ще непризначені чеки</button>}
            {unassignedMessages.length > 0 && <section className="unassigned-text-section"><h4>Текстові повідомлення для перевірки</h4>{visibleUnassignedMessages.length === 0 ? <div className="empty-callout">Текстових повідомлень за цим запитом немає.</div> : <div className="unassigned-list">{visibleUnassignedMessages.map((item) => {
              const suggestedProject = item.suggested_project
                ? projects.find((project) => !project.is_archived && project.name.trim().replace(/\s+/g, " ").toLocaleLowerCase("uk-UA") === item.suggested_project?.trim().replace(/\s+/g, " ").toLocaleLowerCase("uk-UA"))
                : undefined;
              const draft = textReceiptDrafts[item.message_row_id] ?? { projectId: suggestedProject ? String(suggestedProject.id) : (item.classification === "client_payment" && item.suggested_project ? "new" : ""), amount: item.suggested_amount ?? "" };
              const analysisLabel = item.analysis_state === "processing" ? "Розпізнаємо повідомлення…"
                : item.classification === "expense" ? `Схоже на витрату · впевненість: ${labelFor(item.confidence)}`
                  : item.classification === "client_payment" ? `Схоже на надходження від клієнта · ${item.suggested_payment_kind === "advance" ? "аванс" : "оплата клієнта"} · впевненість: ${labelFor(item.confidence)}`
                  : item.classification === "not_expense" ? `Схоже, це не витрата · впевненість: ${labelFor(item.confidence)}`
                    : item.analysis_state === "failed" ? "Не вдалося автоматично розпізнати повідомлення"
                      : item.analysis_state === "complete" ? "Потрібна ручна перевірка" : null;
              return <article className="unassigned-item unassigned-text-item" key={item.message_row_id}>
                <div><strong>Повідомлення {item.message_id} · {localDate(item.sent_at)}{item.sender_id ? ` · Автор ID ${item.sender_id}` : ""}</strong><p className="unassigned-message-text">{item.text}</p>{analysisLabel && <span className="review-flag">{analysisLabel}</span>}{item.suggested_amount && <p className="helper">Знайдена сума: {formatUAH(item.suggested_amount)}{item.suggested_project ? ` · Об’єкт: ${item.suggested_project}` : ""}</p>}{item.analysis_evidence && <p className="helper">Підстава: {item.analysis_evidence}</p>}</div>
                <div className="text-receipt-entry"><label>Сума, грн<input type="number" min="0" step="0.01" value={draft.amount} onChange={(event) => setTextReceiptDrafts((current) => ({ ...current, [item.message_row_id]: { ...draft, amount: event.target.value } }))} placeholder="Наприклад, 3005" /></label><label>Проєкт<select value={draft.projectId} onChange={(event) => setTextReceiptDrafts((current) => ({ ...current, [item.message_row_id]: { ...draft, projectId: event.target.value } }))}><option value="">Оберіть проєкт</option>{projects.filter((project) => !project.is_archived).map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}{item.classification === "client_payment" && item.suggested_project && !suggestedProject && <option value="new">Створити проєкт «{item.suggested_project}»</option>}</select></label></div>
                <div className="action-row"><button className="button button-secondary" disabled={busy || item.analysis_state === "processing"} onClick={() => void act(async () => { await api(`/api/v1/messages/${item.message_row_id}/text-analysis/retry`, { method: "POST", body: JSON.stringify({}) }, csrfToken); await refreshProjectData(); setMessage("Повідомлення надіслано до AI на повторну перевірку."); })}>Надіслати до AI ще раз</button><button className="button button-primary" disabled={busy || !draft.amount || !draft.projectId || (draft.projectId === "new" && !item.suggested_project)} onClick={() => void act(async () => { const isPayment = item.classification === "client_payment"; const endpoint = isPayment ? `/api/v1/messages/${item.message_row_id}/client-payment` : `/api/v1/messages/${item.message_row_id}/text-receipt`; const payload = isPayment ? { ...(draft.projectId === "new" ? { project_name: item.suggested_project } : { project_id: Number(draft.projectId) }), amount: draft.amount, payment_kind: item.suggested_payment_kind ?? "client_payment" } : { project_id: Number(draft.projectId), payable_total: draft.amount }; await api(endpoint, { method: "POST", body: JSON.stringify(payload) }, csrfToken); setTextReceiptDrafts((current) => { const next = { ...current }; delete next[item.message_row_id]; return next; }); await refreshProjectData(); await refreshProjectSummaries(); setMessage(isPayment ? "Надходження від клієнта додано до проєкту." : "Текстове повідомлення додано до проєкту як чек."); })}>{item.classification === "client_payment" ? (draft.projectId === "new" ? "Створити проєкт і додати надходження" : "Додати надходження від клієнта") : "Додати як чек"}</button><button className="button button-secondary" disabled={busy} onClick={() => void act(async () => { await api(`/api/v1/messages/${item.message_row_id}/ignore`, { method: "POST", body: "{}" }, csrfToken); await refreshProjectData(); setMessage("Повідомлення позначено як не витрата."); })}>Не витрата</button><button className="button button-danger-quiet" disabled={busy} onClick={() => void deleteUnassignedTextMessage(item)}>Видалити</button></div>
              </article>;
            })}</div>}{unassignedMessagesHasMore && <button className="button button-secondary load-more" disabled={busy} onClick={() => void act(loadMoreUnassignedMessages)}>Завантажити ще повідомлення</button>}</section>}
            </>}
            {ignoredTextMessages.length > 0 && <details className="archived-projects"><summary>Автоматично позначені як «Не витрата» ({ignoredTextMessages.length})</summary><div className="project-list">{ignoredTextMessages.map((item) => <div className="archived-project-item" key={item.message_row_id}><div><strong>Повідомлення {item.message_id} · {labelFor(item.confidence)} впевненість</strong><span>{item.text}</span>{item.evidence_text && <span>Підстава: {item.evidence_text}</span>}</div><button className="button button-secondary" disabled={busy} onClick={() => void act(async () => { await api(`/api/v1/messages/${item.message_row_id}/restore`, { method: "POST", body: "{}" }, csrfToken); await refreshProjectData(); setMessage("Повідомлення повернуто до черги перевірки."); })}>Повернути в чергу</button></div>)}</div></details>}
            <details className="archived-projects"><summary>Архівні проєкти ({projects.filter((project) => project.is_archived).length})</summary>
              {projects.filter((project) => project.is_archived).length === 0 ? <p className="helper">Архівних проєктів поки немає.</p> : <div className="project-list">{projects.filter((project) => project.is_archived).map((project) => <div className="archived-project-item" key={project.id}><div><strong>{project.name}</strong><span>{quantity(project.receipt_count, "чек", "чеки", "чеків")}</span></div><div className="action-row"><button className="button button-secondary" disabled={busy} onClick={() => void act(() => restoreProject(project.id))}>Повернути</button><button className="button button-danger-quiet" disabled={busy} onClick={() => void removeProject(project.id, project.name)}>Видалити</button></div></div>)}</div>}
            </details>
          </article>
        </div>
      </section>
      </>}
      {view === "reports" && <section className="export-section panel">
        <div className="panel-heading"><div><p className="eyebrow">Витрати за період</p><h3>Параметри звіту</h3></div><span className="state-tag">{reportProjectIds.length} з {projects.length} вибрано</span></div>
        <p className="helper">Враховуються підтверджені чеки у гривнях, зокрема з неперевіреною оплатою. Дата — з чека; якщо її немає, використовується дата повідомлення в UTC.</p>
        <div className="report-dates"><label>Місяць<input type="month" value={reportMonth} onChange={(event) => { const month = event.target.value; setReportMonth(month); if (month) { const [year, number] = month.split("-").map(Number); const last = new Date(Date.UTC(year, number, 0)).getUTCDate(); setReportFrom(`${month}-01`); setReportTo(`${month}-${String(last).padStart(2, "0")}`); } }} /></label><label>Від<input type="date" value={reportFrom} onChange={(event) => { setReportFrom(event.target.value); setReportMonth(""); }} /></label><label>До<input type="date" value={reportTo} onChange={(event) => { setReportTo(event.target.value); setReportMonth(""); }} /></label></div>
        <label className="export-select-all"><input type="checkbox" checked={projects.length > 0 && reportProjectIds.length === projects.length} onChange={(event) => setReportProjectIds(event.target.checked ? projects.map((project) => project.id) : [])} /> Вибрати всі проєкти</label>
        <div className="export-project-list">{projects.map((project) => <label className="export-project-option" key={project.id}><input type="checkbox" checked={reportProjectIds.includes(project.id)} onChange={(event) => setReportProjectIds((current) => event.target.checked ? [...current, project.id] : current.filter((id) => id !== project.id))} /><span><strong>{project.name}</strong><small>{project.is_archived ? "Архівний" : "Активний"}</small></span></label>)}</div>
        <div className="action-row"><button className="button button-primary" disabled={busy || !reportFrom || !reportTo || reportProjectIds.length === 0} onClick={() => { if (reportFrom > reportTo) { setError(errorMessages.invalid_date_range); return; } void act(async () => { const params = new URLSearchParams({ date_from: reportFrom, date_to: reportTo, include_archived: "true" }); const result = await api<{ projects: ProjectSummary[] }>(`/api/v1/projects/summaries?${params}`); setReportResult({ rows: result.projects.filter((row) => reportProjectIds.includes(row.project_id)), from: reportFrom, to: reportTo }); }); }}>Сформувати звіт</button></div>
        {reportResult && <div className="report-results" aria-live="polite"><h3>Витрати за {reportResult.from} — {reportResult.to}</h3>{reportResult.rows.map((row) => <div className="report-result-row" key={row.project_id}><span>{row.project_name}</span><strong>{formatUAH(row.totals_by_currency.filter((item) => item.currency === "UAH").reduce((total, item) => total + Number(item.confirmed_paid) + Number(item.payment_unverified), 0))}</strong></div>)}<div className="report-result-row report-result-total"><span>Разом</span><strong>{formatUAH(reportResult.rows.reduce((sum, row) => sum + row.totals_by_currency.filter((item) => item.currency === "UAH").reduce((total, item) => total + Number(item.confirmed_paid) + Number(item.payment_unverified), 0), 0))}</strong></div></div>}
      </section>}
      {view === "export" && <section className="export-section panel">
        <div className="panel-heading"><div><p className="eyebrow">Формат Excel</p><h3>Проєкти для експорту</h3></div><span className="state-tag">{exportProjectIds.length} з {projects.length} вибрано</span></div>
        <p className="helper">У файл увійдуть розпізнані чеки у гривнях. Експорт містить підсумок для кожного проєкту й окремий аркуш із деталями чеків та текстом Telegram.</p>
        <p className="helper">Період необов’язковий: залиште дати порожніми для експорту за весь час. Використовується дата чека, а за її відсутності — дата повідомлення в UTC.</p>
        <div className="report-dates"><label>Місяць<input type="month" value={exportMonth} onChange={(event) => { const month = event.target.value; setExportMonth(month); if (month) { const [year, number] = month.split("-").map(Number); const last = new Date(Date.UTC(year, number, 0)).getUTCDate(); setExportFrom(`${month}-01`); setExportTo(`${month}-${String(last).padStart(2, "0")}`); } else { setExportFrom(""); setExportTo(""); } }} /></label><label>Від<input type="date" value={exportFrom} onChange={(event) => { setExportFrom(event.target.value); setExportMonth(""); }} /></label><label>До<input type="date" value={exportTo} onChange={(event) => { setExportTo(event.target.value); setExportMonth(""); }} /></label><button className="button button-secondary" type="button" onClick={() => { setExportFrom(""); setExportTo(""); setExportMonth(""); }}>За весь час</button></div>
        <label className="export-select-all"><input type="checkbox" checked={projects.length > 0 && exportProjectIds.length === projects.length} onChange={(event) => setExportProjectIds(event.target.checked ? projects.map((project) => project.id) : [])} /> Вибрати всі проєкти</label>
        {projects.length === 0 ? <div className="empty-callout">Спочатку створіть проєкт або призначте йому чек.</div> : <div className="export-project-list">{[...projects].sort((a, b) => a.created_at.localeCompare(b.created_at)).map((project) => <label className="export-project-option" key={project.id}><input type="checkbox" checked={exportProjectIds.includes(project.id)} onChange={(event) => setExportProjectIds((current) => event.target.checked ? [...current, project.id] : current.filter((id) => id !== project.id))} /><span><strong>{project.name}</strong><small>{project.receipt_count} чеків · створено {localDate(project.created_at)}{project.is_archived ? " · архівний" : ""}</small></span></label>)}</div>}
        <div className="action-row"><button className="button button-primary" disabled={busy || exportProjectIds.length === 0} onClick={downloadProjectExcel}>{busy ? "Готуємо Excel…" : "Завантажити Excel"}</button></div>
      </section>}
      {view === "review" && <section className="review-section">
        <div className="album-section-heading"><div><p className="eyebrow">Перевірка людиною</p><h2>Перевірка чеків</h2><p>Перегляньте оригінал і повідомлення Telegram. Виправлені дані зберігаються окремо від результату моделі.</p></div><button className="button button-secondary" disabled={busy} onClick={() => refreshAction(async () => { await refreshReviewQueue(); await refreshProjectSummaries(); })}>{busy ? "Оновлення…" : "Оновити чергу"}</button></div>
        <div className="review-workspace">
          <aside className="review-queue panel"><div className="panel-heading"><div><p className="eyebrow">Черга перевірки</p><h3>Потребують уваги</h3></div><span className="state-tag">{actionableReviewCount}</span></div>
            <div className="queue-filters"><label>Пошук чеків<input type="search" value={reviewSearch} onChange={(event) => setReviewSearch(event.target.value)} placeholder="Текст, повідомлення або сума" /></label><label>Статус<select value={reviewStatusFilter} onChange={(event) => setReviewStatusFilter(event.target.value)}><option value="all">Усі статуси</option><option value="actionable">Потребують уваги</option>{["processing", "pending", "extracted", "confirmed", "rejected", "possible_duplicate", "duplicate"].map((item) => <option key={item} value={item}>{item === "pending" ? "Потребує перевірки" : item === "extracted" ? "Розпізнано" : labelFor(item)}</option>)}</select></label></div>
            <form className="queue-date-filters" onSubmit={applyReviewFilters}>
              <label>Дата повідомлення від<input type="date" lang="uk-UA" value={reviewDateFrom} onChange={(event) => setReviewDateFrom(event.target.value)} /></label>
              <label>До<input type="date" lang="uk-UA" value={reviewDateTo} onChange={(event) => setReviewDateTo(event.target.value)} /></label>
              <label>Проєкт<select value={reviewProjectId} onChange={(event) => setReviewProjectId(event.target.value)}><option value="">Усі проєкти</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.name}{project.is_archived ? " · архівний" : ""}</option>)}</select></label>
              <div className="action-row"><button className="button button-primary" disabled={busy}>Застосувати</button><button className="button button-secondary" type="button" disabled={busy} onClick={clearReviewFilters}>Очистити</button></div>
            </form>
            {reviewQueue.length === 0 ? <div className="empty-callout">Немає чеків для перевірки.</div> : visibleReviewQueue.length === 0 ? <div className="empty-callout">За цими фільтрами чеків немає.</div> : <div className="review-queue-list">{visibleReviewQueue.map((item) => <button className={`review-queue-item ${reviewDetail?.media_id === item.media_id ? "selected" : ""}`} key={item.media_id} onClick={() => void openReview(item.media_id)}>
              <span className="review-queue-title">{item.amount_missing ? (item.extraction_status === "extracted" ? "Суму не вказано" : labelFor(item.extraction_status)) : `${item.currency ?? ""} ${item.payable_total ?? ""}`}</span>
              <span>{item.chat_label ?? item.source_text ?? `Повідомлення ${item.message_id}`}</span>
              <small>Повідомлення {item.message_id} · {reviewStateLabel(item.status, item.extraction_status, item.payable_total, item.currency)} · {localDate(item.sent_at)}{item.sender_id ? ` · Автор ID ${item.sender_id}` : ""}</small>
            </button>)}</div>}
            {reviewHasMore && <button className="button button-secondary load-more" disabled={busy} onClick={() => void act(loadMoreReviewQueue)}>Завантажити ще чеки</button>}
          </aside>
          {reviewDetailPanel}
        </div>
      </section>}
      {view === "inbox" && <section className="extraction-section">
        <div className="album-section-heading"><div><p className="eyebrow">Обробка зображень</p><h2>Розпізнавання чеків</h2><p>Розпізнані дані не підтверджені. Відсутні або сумнівні суми можна виправити.</p></div><button className="button button-secondary" disabled={busy} onClick={() => refreshAction(async () => { await refreshExtractions(); await refreshReviewQueue(); })}>{busy ? "Оновлення…" : "Оновити"}</button></div>
        {extractions.length === 0 ? <div className="empty-callout">Немає зображень чеків у черзі на розпізнавання.</div> : <div className="extraction-list">{extractions.map((item) => <article className="extraction-card" key={item.media_id}>
          <div className="extraction-card-heading"><div><span className="saved-label">Зображення · повідомлення {item.message_id}</span><h3>{item.payable_total && item.currency ? `${item.currency} ${item.payable_total}` : "Суму потрібно перевірити"}</h3></div><span className={`state-tag ${item.extraction_status === "extracted" ? "good" : ""}`}>{labelFor(item.extraction_status)}</span></div>
          {item.extraction_status === "extracted" ? <div className="extraction-fields">{item.receipt_breakdown.length > 1 && <><strong>Чеків на фото: {item.receipt_breakdown.length}</strong>{item.receipt_breakdown.map((receipt, index) => <span key={index}>Чек {index + 1}: {receipt.payable_total && receipt.currency ? `${receipt.currency} ${receipt.payable_total}` : "суму потрібно перевірити"}</span>)}</>}<span>Документ: {labelFor(item.document_type)}</span><span>Дата: {item.receipt_date ?? "не знайдено"}</span><span>Оплата: {labelFor(item.payment_mark)}</span><span>Тип суми: {labelFor(item.amount_role)} · впевненість: {labelFor(item.amount_confidence)}</span>{item.amount_candidate && !item.payable_total && <span>Непідтверджена сума: {item.amount_candidate}</span>}{item.printed_project_label && <span>Підпис проєкту на чеку: {item.printed_project_label}</span>}{item.uncertainty_reason && <span>Примітка: {item.uncertainty_reason}</span>}{item.evidence_text && <p>{item.evidence_text}</p>}<small>Модель {item.model} · версія запиту {item.prompt_version} · не підтверджено</small></div> : <div className="extraction-fields"><span>Зображення: {labelFor(item.download_state)}</span>{item.attempt_count > 0 && <span>Спроби: {item.attempt_count}</span>}{item.last_error_code && <span className="poll-error">Остання помилка: {errorMessages[item.last_error_code] ?? "Помилка обробки"}</span>}</div>}
        </article>)}</div>}
      </section>}
      </div>
      {view === "projects" && projectReviewModal && <div className="receipt-modal-backdrop" role="presentation" onClick={() => setProjectReviewModal(false)}>
        <section className="receipt-modal" role="dialog" aria-modal="true" aria-label="Перевірка чека" onClick={(event) => event.stopPropagation()}>
          <div className="receipt-modal-heading"><h2>{reviewDetail ? `Перевірка чека №${reviewDetail.media_id}` : "Завантаження чека…"}</h2><button className="button button-secondary" onClick={() => setProjectReviewModal(false)}>Закрити</button></div>
          {error && <div className="notice notice-error" role="alert">{error}</div>}
          {reviewDetailPanel}
        </section>
      </div>}
      {confirmation && <div className="confirmation-backdrop" role="presentation" onClick={() => settleConfirmation(false)}>
        <section className="confirmation-dialog" role="alertdialog" aria-modal="true" aria-labelledby="confirmation-title" aria-describedby="confirmation-message" onClick={(event) => event.stopPropagation()}>
          <div className={`confirmation-icon ${confirmation.tone === "danger" ? "danger" : ""}`} aria-hidden="true">{confirmation.tone === "danger" ? "!" : "?"}</div>
          <p className="eyebrow">Підтвердження дії</p>
          <h2 id="confirmation-title">{confirmation.title}</h2>
          <p id="confirmation-message">{confirmation.message}</p>
          <div className="confirmation-actions">
            <button ref={confirmationCancelButton} className="button button-secondary" type="button" onClick={() => settleConfirmation(false)}>Скасувати</button>
            <button className={`button ${confirmation.tone === "danger" ? "button-danger" : "button-primary"} confirmation-dialog-confirm`} type="button" onClick={() => settleConfirmation(true)}>{confirmation.confirmLabel ?? "Підтвердити"}</button>
          </div>
        </section>
      </div>}
      <footer className="page-foot">Дані Telegram і ключі сеансу не показуються після збереження.</footer>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<React.StrictMode><App /></React.StrictMode>);
