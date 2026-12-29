export interface CaptionPosition { x: number; y: number }

export interface ClipOutro {
  transition: 'dissolve' | 'slide' | 'wipe' | 'recede';
  phrase: number;
  verse: 0;
}

export interface ClipLayout {
  caption_bottom: number;
  caption_size: number;
  caption_margin: number;
  video_width: number;
  video_height: number;
}

export interface ClipCredits {
  title: string;
  has_thumbnail: boolean;
}

export const MAX_ANCHOR = 160;

export interface ClipProgress {
  percent: number;
  remainingSeconds: number | null;
}

export interface ClipJumpRequest {
  readonly requestId: number;
  readonly videoId: string;
  readonly videoTitle: string;
  readonly startSec: number;
  readonly endSec: number;
}

export interface LocalMaterial {
  id: number;
  name: string;
  video: string | null;
  audio: string | null;
  duration: number;
  embedded_audio: boolean;
  tracks: string[];
  layout: ClipLayout | null;
  credits: ClipCredits | null;
}
export type Caption = [startMs: number, endMs: number, text: string];
export interface LocalMaterials {
  open(onProgress?: (message: string) => void): Promise<LocalMaterial | null>;
  openIndexedVideo?(videoId: string): Promise<LocalMaterial>;
  cancelOpen?(): Promise<void>;
  captions(id: number, track: number): Promise<Caption[]>;
  frame(id: number, anchor: string): Promise<string>;
  outro(outro: ClipOutro): Promise<string>;
  render(id: number, track: number, start: number, end: number, anchor: string, outro: ClipOutro, captionPosition: CaptionPosition, captionScale: number,
    onProgress: (progress: ClipProgress) => void): Promise<string>;
  cancel(id: number): Promise<void>;
  showExports(id: number): Promise<void>;
  close(id: number): Promise<void>;
}
