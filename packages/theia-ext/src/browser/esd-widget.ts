import { inject, injectable, postConstruct } from "@theia/core/shared/inversify";
import { AbstractViewContribution, BaseWidget, type FrontendApplicationContribution,
  OpenerService, open } from "@theia/core/lib/browser";
import URI from "@theia/core/lib/common/uri";
import { EsdService } from "../common/esd-service";
import type { ProposalPhase, StagedProposal } from "@esd-ai/core";

@injectable()
export class EsdWidget extends BaseWidget {
  static readonly ID = 'esd-ai-workbench';
  @inject(EsdService) protected readonly service!: EsdService;
  @inject(OpenerService) protected readonly opener!: OpenerService;
  private output = document.createElement('section');
  private statusLine = document.createElement('p');
  private buttons: HTMLButtonElement[] = [];
  private trusted = false;
  constructor() {
    super();
    this.id = EsdWidget.ID;
    this.title.label = 'ESD AI';
    this.title.caption = 'Embedded development · proposals, gates and traceability';
    this.title.closable = true;
    this.title.iconClass = 'codicon codicon-shield';
    this.node.style.cssText = 'padding:24px;overflow:auto;max-width:1200px;box-sizing:border-box';
  }
  @postConstruct()
  protected initialize(): void {
    const heading = document.createElement('h1'); heading.textContent = 'ESD AI Workbench';
    const intro = document.createElement('p'); intro.textContent = 'Propose a change, verify it, and review the evidence before applying it.';
    const trust = document.createElement('label');
    const check = document.createElement('input'); check.type = 'checkbox';
    check.addEventListener('change', () => { this.trusted = check.checked; });
    trust.append(check, ' I trust this workspace to run development tools.');
    const controls = document.createElement('div'); controls.style.cssText = 'display:flex;gap:12px;flex-wrap:wrap;margin:20px 0';
    this.button(controls, 'Run M1 gates', () => this.showGates('M1'));
    this.button(controls, 'Run M3 gates', () => this.showGates('M3'));
    this.button(controls, 'Explore traceability', () => this.showTrace());
    const label = document.createElement('label'); label.textContent = 'Development phase';
    const phase = document.createElement('select'); phase.setAttribute('aria-label', 'Development phase');
    for (const [value, text] of [['code','Coding'],['unittest','Unit tests'],['swrq','Requirements'],['swa','Architecture'],['design','Detailed design']]) {
      const option = document.createElement('option'); option.value = value; option.textContent = text; phase.append(option);
    }
    label.append(phase);
    const request = document.createElement('textarea'); request.setAttribute('aria-label','Describe the change');
    request.placeholder = 'Describe the change and the requirement or design IDs it addresses…';
    request.style.cssText = 'display:block;width:100%;min-height:100px;margin:12px 0;box-sizing:border-box';
    const propose = document.createElement('div');
    this.button(propose, 'Generate and verify proposal', async () => {
      const result = await this.service.propose(phase.value as ProposalPhase, request.value);
      this.showProposal(result);
    });
    this.statusLine.setAttribute('role','status'); this.statusLine.setAttribute('aria-live','polite');
    this.output.setAttribute('aria-label','Verification results');
    this.node.append(heading,intro,trust,controls,label,request,propose,this.statusLine,this.output);
    void this.service.status().then(s => { this.statusLine.textContent = `Workspace: ${s.workspace} · Model: ${s.model}`; })
      .catch(e => { this.statusLine.textContent = String(e); });
  }
  private button(parent: HTMLElement, label: string, action: () => Promise<void>): void {
    const button = document.createElement('button'); button.textContent = label; button.className = 'theia-button';
    this.buttons.push(button); parent.append(button);
    button.addEventListener('click', () => {
      if (!this.trusted) { this.statusLine.textContent = 'Confirm workspace trust before running tools.'; return; }
      this.buttons.forEach(b => b.disabled = true); this.statusLine.textContent = 'Working…';
      void action().then(() => { this.statusLine.textContent = 'Finished. Review the results below.'; })
        .catch(e => { this.statusLine.textContent = `Unable to complete: ${String(e)}`; })
        .finally(() => { this.buttons.forEach(b => b.disabled = false); });
    });
  }
  private table(headers: string[], rows: string[][]): HTMLTableElement {
    const table = document.createElement('table'); table.style.cssText = 'width:100%;border-collapse:collapse;margin:16px 0';
    const head = table.createTHead().insertRow();
    headers.forEach(text => { const cell = document.createElement('th'); cell.textContent = text; cell.style.textAlign = 'left'; head.append(cell); });
    const body = table.createTBody();
    rows.forEach(values => { const row = body.insertRow(); values.forEach(text => { const cell = row.insertCell(); cell.textContent = text; cell.style.cssText = 'padding:10px 8px;border-bottom:1px solid var(--theia-panel-border)'; }); });
    return table;
  }
  private async showGates(profile: 'M1'|'M3'): Promise<void> {
    const data = await this.service.gates(profile);
    const results = (data.gates ?? {}) as Record<string,{ status: string; summary?: string }>;
    const heading = document.createElement('h2'); heading.textContent = `${profile} verification — ${String(data.status)}`;
    this.output.replaceChildren(heading, this.table(['Gate','Status','Evidence summary'],
      Object.entries(results).map(([id,r]) => [id,r.status,r.summary ?? ''])));
  }
  private async showTrace(): Promise<void> {
    const data = await this.service.trace();
    const heading = document.createElement('h2'); heading.textContent = 'Traceability · R1–R4';
    const summary = document.createElement('p'); summary.textContent = String(data.summary ?? '');
    const violations = (data.violations ?? []) as Array<{ rule: string; item_id: string; message: string }>;
    this.output.replaceChildren(heading,summary,this.table(['Rule','Artifact','Finding'], violations.map(v => [v.rule,v.item_id,v.message])));
  }
  private showProposal(result: StagedProposal): void {
    const heading = document.createElement('h2'); heading.textContent = result.summary;
    const note = document.createElement('p'); note.textContent = result.status === 'pass'
      ? 'Verification passed. Human review is pending; the working files have not been changed.'
      : 'Verification did not pass. Review the findings before continuing.';
    this.output.replaceChildren(heading,note,this.table(['Proposed file'],result.files.map(f => [f.path])));
    const review = document.createElement('button'); review.className='theia-button'; review.textContent='Open proposed patch';
    review.addEventListener('click', () => { void open(this.opener, new URI(result.patchPath).withScheme('file')); });
    this.output.append(review);
    if (result.gates) this.output.append(this.table(['Gate','Status','Summary'],Object.entries(result.gates).map(([id,r])=>[id,r.status,r.summary??''])));
  }
}

@injectable()
export class EsdViewContribution extends AbstractViewContribution<EsdWidget> implements FrontendApplicationContribution {
  constructor() {
    super({ widgetId: EsdWidget.ID, widgetName: 'ESD AI', defaultWidgetOptions: { area: 'main' }, toggleCommandId: 'esd-ai.openWorkbench' });
  }
  async initializeLayout(): Promise<void> { await this.openView({ activate: true }); }
}
