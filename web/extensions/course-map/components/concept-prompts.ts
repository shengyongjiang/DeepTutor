/**
 * The concept graph's AI hand-offs.
 *
 * Every AI action on this page ends the same way: the prompt is written here,
 * handed to the chat composer through the same sessionStorage hand-off the
 * rest of the app uses (``lib/pending-prompt.ts``), and the learner presses
 * enter there. Nothing is sent behind their back, and the prompt names the
 * concept rather than "this", because the chat page starts a fresh turn with
 * no idea which card was open.
 */
import { setPendingPrompt } from "@/lib/pending-prompt";
import { scopedUrl } from "@/lib/workspace-scope";
import type { ConceptNode } from "@/extensions/course-map/api";

function titled(concept: ConceptNode): string {
  const name = concept.zh || concept.en || concept.id;
  return concept.en && concept.en !== name ? `${name}（${concept.en}）` : name;
}

/** 「让 AI 讲解」: the concept, the lecture it lives in, and what to check. */
export function conceptExplainPrompt(concept: ConceptNode, zh: boolean): string {
  const lecture = concept.lecture
    ? `第 ${concept.lecture} 讲${concept.lecture_title ? `「${concept.lecture_title}」` : ""}`
    : "当前课程";
  if (zh) {
    return `请结合当前课程知识库，讲解概念「${titled(concept)}」。它在${lecture}里出现：先说明它解决什么问题，再说明它容易和什么混，最后给我一道能检验「能用」的小题。`;
  }
  const where = concept.lecture
    ? `lecture ${concept.lecture}${concept.lecture_title ? ` (${concept.lecture_title})` : ""}`
    : "this course";
  return `Using this course's knowledge base, explain the concept "${titled(
    concept,
  )}" from ${where}: what problem it solves, what it is easily confused with, and one small task that would show I can actually use it.`;
}

/** 「AI 对比」: two confusable concepts, side by side. */
export function conceptContrastPrompt(
  left: ConceptNode,
  right: ConceptNode,
  zh: boolean,
): string {
  if (zh) {
    return `请结合当前课程知识库，对比概念「${titled(left)}」与「${titled(right)}」的核心区别、适用场景与常见易混点。`;
  }
  return `Using this course's knowledge base, contrast the concepts "${titled(
    left,
  )}" and "${titled(right)}": their core difference, when each one applies, and the mistakes learners usually make.`;
}

/** Hand a prompt to the chat composer and go there. */
export function openChatWithPrompt(push: (href: string) => void, prompt: string): void {
  setPendingPrompt(prompt);
  push(scopedUrl("/chat"));
}
