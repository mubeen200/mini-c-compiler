import { Cpu } from 'lucide-react';
import { ArtifactLink, CodeBlock, CopyButton, PageHeading, Panel } from '../ui.jsx';

export function MipsView({ artifact, build }) {
    return <div className="stack">
        <PageHeading title="MIPS assembly">
            <CopyButton text={artifact.assembly} label="Copy assembly" />
            <ArtifactLink primary build={build} name="program.asm">Download program.asm</ArtifactLink>
        </PageHeading>
        <Panel title="Target assembly" icon={Cpu}>
            <CodeBlock text={artifact.assembly} syntax="mips" maxHeight="690px" />
        </Panel>
    </div>;
}
