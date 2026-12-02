import { useEffect, useRef, useState } from 'react';

interface AudioPlayerProps {
  src: string | null;
  title?: string;
  speaker?: string;
  autoPlay?: boolean;
}

type PlaybackState = 'unavailable' | 'loading' | 'ready' | 'playing' | 'paused' | 'error';

function fmtTime(sec: number): string {
  if (!Number.isFinite(sec) || sec < 0) return '0:00.0';
  const mins = Math.floor(sec / 60);
  const rem = (sec % 60).toFixed(1).padStart(4, '0');
  return `${mins}:${rem}`;
}

export function AudioPlayer({
  src,
  title = 'No audio selected',
  speaker,
  autoPlay = false,
}: AudioPlayerProps) {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [playbackState, setPlaybackState] = useState<PlaybackState>(
    src ? 'loading' : 'unavailable'
  );
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    const el = audioRef.current;
    setCurrentTime(0);
    setDuration(0);
    setErrorMsg(null);

    if (!src) {
      if (el) {
        el.pause();
        el.removeAttribute('src');
      }
      setPlaybackState('unavailable');
      return;
    }

    setPlaybackState('loading');
    if (el) {
      el.pause();
      el.currentTime = 0;
      el.load();
      if (autoPlay) {
        void el.play().catch((err) => {
          setPlaybackState('paused');
          setErrorMsg(
            err instanceof Error
              ? `Playback could not start automatically: ${err.message}`
              : 'Click Play to start audio playback.'
          );
        });
      }
    }
  }, [src, autoPlay]);

  const togglePlay = async () => {
    const el = audioRef.current;
    if (!el || !src) return;
    setErrorMsg(null);

    if (el.paused) {
      try {
        await el.play();
      } catch (err) {
        setPlaybackState('error');
        setErrorMsg(
          err instanceof Error
            ? `Audio playback failed: ${err.message}`
            : 'Audio playback failed.'
        );
      }
    } else {
      el.pause();
    }
  };

  const stateBadge =
    playbackState === 'playing'
      ? 'badge-ok'
      : playbackState === 'error'
        ? 'badge-danger'
        : playbackState === 'ready' || playbackState === 'paused'
          ? 'badge-accent'
          : 'badge-neutral';

  const stateLabel: Record<PlaybackState, string> = {
    unavailable: 'Audio unavailable',
    loading: 'Loading audio...',
    ready: 'Ready to play',
    playing: 'Playing',
    paused: 'Paused',
    error: 'Playback failed',
  };

  const isPlaying = playbackState === 'playing';
  const controlsDisabled = !src || playbackState === 'unavailable' || playbackState === 'error';

  return (
    <div
      style={{
        backgroundColor: 'var(--bg-input)',
        border: '1px solid var(--border-subtle)',
        borderRadius: 'var(--radius-sm)',
        padding: 12,
      }}
    >
      <div className="actions-row" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
        <div className="actions-row">
          <strong style={{ fontSize: '0.88rem' }}>{title}</strong>
          {speaker && <span className="badge badge-accent">{speaker}</span>}
          <span className={`badge ${stateBadge}`}>{stateLabel[playbackState]}</span>
        </div>
        <span className="stat-meta">
          {fmtTime(currentTime)} / {fmtTime(duration)}
        </span>
      </div>

      <audio
        ref={audioRef}
        src={src ?? undefined}
        preload="metadata"
        onLoadedMetadata={(e) => {
          const d = e.currentTarget.duration;
          if (Number.isFinite(d) && d > 0) {
            setDuration(d);
          }
        }}
        onCanPlay={() => {
          setPlaybackState((prev) => (prev === 'playing' ? 'playing' : 'ready'));
        }}
        onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
        onPlay={() => {
          setErrorMsg(null);
          setPlaybackState('playing');
        }}
        onPause={() => {
          setPlaybackState((prev) => (prev === 'error' ? 'error' : 'paused'));
        }}
        onEnded={() => {
          setPlaybackState('paused');
        }}
        onSeeking={(e) => setCurrentTime(e.currentTarget.currentTime)}
        onError={() => {
          setPlaybackState('error');
          setErrorMsg('Unable to load audio stream from backend. Check that the audio file exists.');
        }}
      />

      {errorMsg && (
        <div className="stat-meta" style={{ color: 'var(--danger)', marginBottom: 8 }} role="alert">
          {errorMsg}
        </div>
      )}

      <div className="actions-row">
        <button
          type="button"
          className="btn btn-primary btn-sm"
          disabled={controlsDisabled}
          onClick={() => void togglePlay()}
        >
          {isPlaying ? 'Pause' : 'Play'}
        </button>
        <input
          aria-label="Seek audio"
          type="range"
          min={0}
          max={duration || 0}
          step={0.1}
          value={currentTime}
          disabled={controlsDisabled || duration <= 0}
          onChange={(e) => {
            const val = Number(e.target.value);
            if (audioRef.current) audioRef.current.currentTime = val;
            setCurrentTime(val);
          }}
          style={{ flex: 1, accentColor: 'var(--accent)' }}
        />
      </div>
    </div>
  );
}
