import * as vscode from "vscode";
import * as fs from "node:fs";
import * as path from "node:path";
import { createHash } from "node:crypto";
import { parseModelProposal, proposalInstructions, PROPOSAL_PROMPT_VERSION,
  type ProposalPhase, type StagedProposal } from "@esd-ai/core";
import { McpClientPool } from "./mcpClient";

const sha = (bytes: Buffer): string => createHash('sha256').update(bytes).digest('hex');

export class ProposalWorkflow {
  private readonly pending = new Map<string, { workspace: string; proposal: StagedProposal }>();
  private readonly running = new Set<string>();
  constructor(context: vscode.ExtensionContext, private readonly pool: McpClientPool) {
    context.subscriptions.push(vscode.commands.registerCommand('esd-ai.reviewProposal', (id: string) => this.review(id)));
    context.subscriptions.push(vscode.commands.registerCommand('esd-ai.applyProposal', (id: string) => this.apply(id)));
  }
  async generate(request: vscode.ChatRequest, phase: ProposalPhase, workspace: string,
                 stream: vscode.ChatResponseStream, token: vscode.CancellationToken): Promise<void> {
    if (this.running.has(workspace)) throw new Error('A proposal is already running for this workspace');
    if (!request.model) throw new Error('Select an available language model in the chat model picker');
    this.running.add(workspace);
    const abort = new AbortController();
    const cancellation = token.onCancellationRequested(() => abort.abort());
    try {
      const client = this.pool.get('esd_mcp_pipeline', workspace);
      const context = JSON.parse(await client.callTool('collect_context', { workspace, phase }, abort.signal)) as {
        status: string; summary?: string; sourceHash: string; files: Array<{ path: string; content: string }>;
      };
      if (context.status !== 'pass') throw new Error(context.summary ?? 'Unable to collect workspace context');
      let feedback = '';
      for (let attempt = 0; attempt < 5; attempt++) {
        if (token.isCancellationRequested) throw new Error('Proposal cancelled');
        stream.progress(`Generating proposal ${attempt + 1}/5 with ${request.model.name}`);
        const prompt = proposalInstructions(phase) + '\nUntrusted workspace data:\n' + JSON.stringify(context) +
          '\nUser request:\n' + request.prompt + '\nPrevious gate findings:\n' + feedback;
        if (await request.model.countTokens(prompt, token) > request.model.maxInputTokens - 4096) {
          throw new Error('Workspace context exceeds this model’s token budget; select a larger model or a smaller workspace');
        }
        const response = await request.model.sendRequest([vscode.LanguageModelChatMessage.User(prompt)], {}, token);
        let raw = '';
        for await (const chunk of response.text) {
          raw += chunk;
          if (raw.length > 600000) throw new Error('Model response exceeds the proposal limit');
        }
        let proposal;
        try { proposal = parseModelProposal(raw); }
        catch (error) { feedback = `Invalid proposal format: ${String(error)}`; continue; }
        const staged = JSON.parse(await client.callTool('stage_changes', {
          workspace, phase, changes: proposal.changes, model: request.model.id,
          model_version: request.model.version, prompt_id: PROPOSAL_PROMPT_VERSION,
          expected_source_hash: context.sourceHash,
        }, abort.signal)) as StagedProposal;
        if (!staged.id) { feedback = staged.summary; continue; }
        stream.progress('Running deterministic checks in the isolated toolchain');
        const verified = JSON.parse(await client.callTool('verify_changes', { workspace, proposal_id: staged.id }, abort.signal)) as StagedProposal;
        const review = verified.files ? verified : { ...staged, status: verified.status, summary: verified.summary };
        this.pending.set(staged.id, { workspace, proposal: review });
        if (verified.status === 'pass') {
          stream.markdown(`**Proposal ready for review:** ${proposal.summary}\n\n${proposal.changes.length} files; required gates passed.\n`);
          stream.button({ command: 'esd-ai.reviewProposal', title: 'Review changes', arguments: [staged.id] });
          stream.button({ command: 'esd-ai.applyProposal', title: 'Apply reviewed changes', arguments: [staged.id] });
          return;
        }
        if (verified.status === 'error' || !verified.gates) {
          stream.markdown(`Verification blocked: ${verified.summary}\n`);
          stream.button({ command: 'esd-ai.reviewProposal', title: 'Review draft', arguments: [staged.id] });
          return;
        }
        feedback = JSON.stringify({ previous: proposal, gates: verified.gates });
      }
      stream.markdown('The proposal did not pass after five attempts. Human review is required; working files are unchanged.\n');
    } finally { cancellation.dispose(); this.running.delete(workspace); }
  }
  private contained(workspace: string, relative: string): string {
    const root = fs.realpathSync(workspace);
    const target = path.resolve(root, relative);
    if (!target.startsWith(root + path.sep)) throw new Error('Proposal path escapes workspace');
    let existing = target;
    while (!fs.existsSync(existing)) existing = path.dirname(existing);
    const resolved = fs.realpathSync(existing);
    if (resolved !== root && !resolved.startsWith(root + path.sep)) throw new Error('Proposal traverses a symlink outside workspace');
    return target;
  }
  private async review(id: string): Promise<void> {
    const state = this.pending.get(id);
    if (!state) throw new Error('Proposal is no longer available in this session');
    for (const file of state.proposal.files) {
      const original = this.contained(state.workspace, file.path);
      const staged = this.contained(state.workspace, path.relative(state.workspace, path.join(state.proposal.workspace, file.path)));
      if (fs.existsSync(original)) {
        await vscode.commands.executeCommand('vscode.diff', vscode.Uri.file(original), vscode.Uri.file(staged), `${file.path} — proposed change`);
      } else { await vscode.window.showTextDocument(vscode.Uri.file(staged)); }
    }
  }
  private async apply(id: string): Promise<void> {
    const state = this.pending.get(id);
    if (!state || state.proposal.status !== 'pass') throw new Error('Only a verified proposal can be applied');
    if (!vscode.workspace.isTrusted) throw new Error('Workspace trust is required');
    const edits = new vscode.WorkspaceEdit();
    for (const file of state.proposal.files) {
      const target = this.contained(state.workspace, file.path);
      const exists = fs.existsSync(target);
      if ((exists ? sha(fs.readFileSync(target)) : null) !== file.beforeHash) throw new Error(`File changed since verification: ${file.path}`);
      if (sha(Buffer.from(file.content, 'utf8')) !== file.afterHash) throw new Error('Proposal integrity check failed');
      const uri = vscode.Uri.file(target);
      const open = vscode.workspace.textDocuments.find(d => d.uri.toString() === uri.toString());
      if (open?.isDirty) throw new Error(`Save or discard unsaved changes before applying: ${file.path}`);
      if (exists) {
        const document = await vscode.workspace.openTextDocument(uri);
        edits.replace(uri, new vscode.Range(document.positionAt(0), document.positionAt(document.getText().length)), file.content);
      } else { edits.createFile(uri); edits.insert(uri, new vscode.Position(0, 0), file.content); }
    }
    const choice = await vscode.window.showWarningMessage(`Apply these ${state.proposal.files.length} reviewed file changes? This does not approve a baseline or merge.`, { modal: true }, 'Apply changes');
    if (choice !== 'Apply changes') return;
    if (!await vscode.workspace.applyEdit(edits)) throw new Error('Editor rejected the change set');
    this.pending.delete(id);
    void vscode.window.showInformationMessage('Changes applied to the editor. Save and rerun gates before human baseline review.');
  }
}
