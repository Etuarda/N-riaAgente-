import { guideActions, type GuideAction } from "../guide/actions";

export const taskActions = {
  ...guideActions,
  records_filter: {
    label: "Pesquisar registros da base",
    description: "Informe uma cidade, CNAE ou termo a cada execução.",
  },
} as const;
export type TaskAction = GuideAction | "records_filter";
export function isTaskAction(value: string | undefined): value is TaskAction {
  return !!value && Object.hasOwn(taskActions, value);
}

// Only declared, visible, enabled application controls are observed. No text,
// coordinates, input values, URLs, IDs of customers or arbitrary DOM selectors.
export function demonstratedAction(event: MouseEvent): TaskAction | undefined {
  if (!event.isTrusted || !(event.target instanceof Element)) return;
  const control = event.target.closest<HTMLButtonElement>(
    "button[data-task-action]",
  );
  if (!control || control.disabled || !control.getClientRects().length) return;
  const action = control.dataset.taskAction;
  return isTaskAction(action) ? action : undefined;
}

export function taskViewReady(action: TaskAction): boolean {
  return [...document.querySelectorAll<HTMLElement>("[data-task-view]")].some(
    (el) => el.dataset.taskView === action && el.getClientRects().length > 0,
  );
}

export const requiresReview = new Set<TaskAction>([
  "brand",
  "diagnosis",
  "metrics",
  "plan",
  "csv",
  "whatsapp",
  "data",
]);

export async function waitForTaskView(
  action: TaskAction,
  signal: AbortSignal,
): Promise<void> {
  // Give React time to commit the requested transition, then verify the
  // allowlisted view. Never fall back to clicking guessed selectors.
  const deadline = Date.now() + 12000;
  do {
    await new Promise<void>((resolve) => setTimeout(resolve, 120));
    if (signal.aborted) throw Error("Execução interrompida.");
    if (taskViewReady(action)) return;
  } while (Date.now() < deadline);
  throw Error("Etapa não disponível. Confira a base, marca ou conexão.");
}
