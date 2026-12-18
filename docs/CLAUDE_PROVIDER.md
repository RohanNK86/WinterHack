# Saathi through the Claude API

The backend supports `LLM_PROVIDER=anthropic` when Bedrock model invocation is unavailable. The default remains `bedrock`; switching requires a backend deployment. Amplify needs no provider key or rebuild.

Store the Claude API key as `anthropic_api_key` in the existing Secrets Manager JSON secret `raasta/runtime`, preserving its other fields. Never put the key in frontend configuration or git. Lambda already has permission to read this secret.

For the Windows deployment helper, use `-LlmProvider anthropic`. The optional `-AnthropicModelId` defaults to `claude-haiku-5-5`. Keep the deployment's existing account, region, authorization, web origin, and live/fake settings. Run `-Action Prepare` to review the synthesized stack before deploying.

Transcribe still converts recorded Hindi speech to text, Claude writes the response using the Memory Book tools, and Polly speaks it. Cedar authorization, source citations, number/day checks, question logging, and Bedrock Guardrails remain active. Claude questions are screened with ApplyGuardrail before inference; generated answers must pass its grounding check. If Guardrails is unavailable, Saathi returns `llm_unavailable`; this provider switch does not bypass that dependency.

After deployment, verify a text question with a known Memory Book answer, then a fresh watch callback with spoken Hindi. A standalone Claude API success does not prove the complete voice flow works within the webhook deadline.
