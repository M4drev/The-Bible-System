import type { Workspace } from '../../domain/workspace';
export interface WorkspaceStorage { load(): Workspace | null; save(value: Workspace): void }
