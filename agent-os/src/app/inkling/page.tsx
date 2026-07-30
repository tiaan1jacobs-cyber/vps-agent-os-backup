import UnifiedChat from "@/components/UnifiedChat";

export default function InklingRoute() {
  return (
    <div className="flex flex-col h-[calc(100vh-180px)]">
      <div className="mb-3">
        <div className="text-[10px] uppercase tracking-widest text-[var(--cream-mute)]">Hugging Face Inference Providers</div>
        <div className="text-[20px] font-medium text-[var(--cream)]">Inkling</div>
        <div className="text-[11.5px] text-[var(--cream-dim)]">Thinking Machines Lab · shared VPS brain connected</div>
      </div>
      <UnifiedChat defaultAgent="inkling" showAgentSwitcher={false} />
    </div>
  );
}
