export type ExpertWidgetConfig = {
  chatbotId: string;
  apiBaseUrl: string;
  language?: string;
};

/**
 * Mount point only. Network calls and rich rendering will be added after the
 * public chat API applies rate limits and server-side chatbot resolution.
 */
export function mountExpertWidget(element: HTMLElement, config: ExpertWidgetConfig): void {
  element.replaceChildren();
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "Ask a question";
  button.setAttribute("aria-label", "Open the assistant");
  button.dataset.chatbotId = config.chatbotId;
  button.dataset.language = config.language ?? "en";
  button.addEventListener("click", () => {
    // Intentionally inactive until the API endpoint and consent behavior exist.
    button.textContent = "Assistant setup is in progress";
  });
  element.append(button);
}
