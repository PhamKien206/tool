import type { QuizQuestion } from '../types';

export const QUIZ_SCREEN = '#screen-game';
export const QUIZ_CONTAINER = '[data-testid="quiz-container"], [data-cy="quiz-container"]';
export const QUESTION_STEM = '[data-highlight-block="stem"]';
const OPTION_TEXT = '[data-highlight-block^="option:"]';

const RESIZABLE_QUESTION = '.resizable-text:has(> .resizable)';

const QUESTION_SELECTORS = [
  RESIZABLE_QUESTION,
  `[data-testid="text-renderer"]:has(${QUESTION_STEM}), ${QUESTION_STEM}`,
  '[data-testid="question-text"], [data-cy="question-text"], .question-text, .question-text-container, .question-title',
  '[data-testid="question-content"], [data-cy="question-content"], .question-content',
  '[data-testid="question-container"], [data-cy="question-container"], .question-container, [role="heading"], h1, h2, h3',
];

const OPTION_SELECTORS = [
  '.option, .answer-option, [role="radio"], [role="checkbox"], [role="option"], [data-testid="option"], [data-cy="option"], label:has(input[type="radio"], input[type="checkbox"])',
  '[data-testid^="option-"], [data-cy^="option-"], [data-testid^="answer-option"], .option-container, .option-text',
];

const OPTIONS_GROUP = [
  '.options-container', '.options-grid', '.option-grid', '.answer-options', '.answer-options-container', '.options',
  '[data-testid="options-container"]', '[data-cy="options-container"]',
  '[data-testid="answer-options"]', '[role="radiogroup"]', '[role="listbox"]',
].join(', ');
const OPTION_CONTROLS = 'button, [role="button"], [tabindex="0"]';
const CHECKBOX = 'input[type="checkbox"], [role="checkbox"]';
const RADIO_OR_CHECKBOX = 'input[type="radio"], [role="radio"], ' + CHECKBOX;
const MULTISELECT = '[aria-multiselectable="true"], [data-question-type="msq" i], [data-question-type="multiple_select" i]';
const TEXT_ANSWER = [
  'input:not([type])', 'input[type="text"]', 'input[type="number"]', 'textarea', '[role="textbox"]', '[contenteditable="true"]',
].join(', ');
const EDITABLE_ANSWER = `:is(${TEXT_ANSWER}):not(:disabled, [readonly], [aria-disabled="true"], [aria-readonly="true"])`;
const TEXT_LIMIT = 12_000;

function visible(node: Element): node is HTMLElement {
  return node instanceof HTMLElement
    && node.getClientRects().length > 0
    && !node.closest('[hidden], [aria-hidden="true"]')
    && node.checkVisibility({ visibilityProperty: true, opacityProperty: true });
}

/** True when the node shows content that plain text cannot carry (images, formulas, media). */
function hasVisibleMedia(node: HTMLElement): boolean {
  const media = node.querySelectorAll('img, canvas, video, audio, iframe, .katex, mjx-container');
  return Array.from(media).some((item) => !item.closest('[aria-hidden="true"], [role="presentation"]')
    && item.checkVisibility({ visibilityProperty: true, opacityProperty: true }));
}

function normalizeText(text: string): string {
  return text.replace(/[^\S\r\n]+/g, ' ').replace(/\n{2,}/g, '\n').trim();
}

function readQuestionText(node: HTMLElement, answerFields: HTMLElement[]): string {
  const inlineFields = answerFields.filter((field) => node.contains(field));
  if (inlineFields.length === 0) return normalizeText(node.innerText);
  if (inlineFields.includes(node)) return '';

  // Preserve the position of inline blanks without including text the user has typed.
  const range = node.ownerDocument.createRange();
  range.selectNodeContents(node);
  const parts: string[] = [];
  for (const field of inlineFields) {
    range.setEndBefore(field);
    parts.push(range.toString(), '___');
    range.setEnd(node, node.childNodes.length);
    range.setStartAfter(field);
  }
  parts.push(range.toString());
  return normalizeText(parts.join(''));
}

function outerVisible(root: Element, selector: string): HTMLElement[] {
  const nodes = Array.from(root.querySelectorAll(selector)).filter(visible);
  const matches = new Set<Element>(nodes);
  return nodes.filter((node) => {
    for (let parent = node.parentElement; parent && parent !== root; parent = parent.parentElement) {
      if (matches.has(parent)) return false;
    }
    return true;
  });
}

function findOptions(quiz: HTMLElement): HTMLElement[] {
  const markedOptions = outerVisible(quiz, OPTION_TEXT);
  if (markedOptions.length >= 2) return markedOptions;

  const group = outerVisible(quiz, OPTIONS_GROUP)[0];
  const scope = group ?? quiz;
  for (const selector of OPTION_SELECTORS) {
    const options = outerVisible(scope, selector);
    if (options.length >= 2) return options;
  }
  return group ? outerVisible(group, OPTION_CONTROLS) : [];
}

function findMarkedOptionControl(option: HTMLElement, quiz: HTMLElement): HTMLElement {
  // The choice text and its radio or checkbox can be siblings in the same row.
  for (let row = option.parentElement; row && row !== quiz; row = row.parentElement) {
    if (row.querySelectorAll(OPTION_TEXT).length > 1) break;
    if (row.matches('button, label, [role="option"], ' + RADIO_OR_CHECKBOX)
      || row.querySelector(RADIO_OR_CHECKBOX)) return row;
  }
  return option;
}

export function findQuizContainer(): HTMLElement | undefined {
  const screen = document.querySelector(QUIZ_SCREEN);
  const scope = screen ?? document.body;
  const container = Array.from(scope.querySelectorAll(QUIZ_CONTAINER)).filter(visible).at(-1);
  if (screen && container) return container;

  // The text renderer can appear without the game wrapper. Keep each stem with its own choices.
  const stems = outerVisible(scope, QUESTION_STEM);
  const previousStem = stems.at(-2);
  for (let parent = stems.at(-1)?.parentElement; parent && scope.contains(parent); parent = parent.parentElement) {
    if (previousStem && parent.contains(previousStem)) break;
    if (outerVisible(parent, OPTION_TEXT).length >= 2) return parent;
  }
  return undefined;
}

export function readQuizQuestion(
  container: HTMLElement,
): { quiz: QuizQuestion; key: string; anchor: HTMLElement; answerControls: HTMLElement[] } | undefined {
  const options = findOptions(container);
  if (options.length > 20) return undefined;
  const hasChoices = options.length >= 2;
  const answerFields = hasChoices ? [] : outerVisible(container, EDITABLE_ANSWER);
  if (!hasChoices && answerFields.length === 0) return undefined;

  const optionControls = options.map((option) => option.matches(OPTION_TEXT)
    ? findMarkedOptionControl(option, container)
    : option);
  const choices = hasChoices ? options.map((option, index) => hasVisibleMedia(optionControls[index])
    ? ''
    : normalizeText(option.innerText)) : [];
  if (choices.some((choice) => !choice)) return undefined;
  let questionType: QuizQuestion['questionType'];
  if (!hasChoices) {
    questionType = 'fill_in_the_blank';
  } else if (container.matches(MULTISELECT) || container.querySelector(MULTISELECT)
    || optionControls.some((control) => control.matches(CHECKBOX) || control.querySelector(CHECKBOX))) {
    questionType = 'multiple_select';
  }
  const answerControls = hasChoices ? optionControls : answerFields;

  for (const selector of QUESTION_SELECTORS) {
    const anchor = outerVisible(container, selector).find((node) => !node.closest(OPTIONS_GROUP)
      && !options.some((option) => node.contains(option) || option.contains(node))
      && !answerFields.some((field) => field.contains(node)));
    if (!anchor) continue;
    const textSource = anchor.matches(RESIZABLE_QUESTION) ? anchor.querySelector<HTMLElement>(':scope > .resizable') : anchor;
    if (!textSource || !visible(textSource)) continue;
    // The question shows an image or formula: weaker selectors would only find part of its text,
    // so report it as unreadable and let the user use the screenshot mode instead.
    if (hasVisibleMedia(textSource)) return undefined;
    const question = readQuestionText(textSource, answerFields);
    if (!question || question.length + choices.join('').length > TEXT_LIMIT) continue;
    const quiz: QuizQuestion = { question, choices, questionType };
    return { quiz, key: JSON.stringify([container.dataset.quesid, quiz]), anchor, answerControls };
  }
  return undefined;
}
