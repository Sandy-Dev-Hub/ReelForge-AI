import { useState } from 'react';
import type { ProjectSpeaker } from '../../types';

interface SpeakerManagerProps {
  speakers: ProjectSpeaker[];
  activeSpeakerName: string;
  onSelectSpeaker: (name: string) => void;
  onAddSpeaker: (name: string) => Promise<void>;
}

export function SpeakerManager({
  speakers,
  activeSpeakerName,
  onSelectSpeaker,
  onAddSpeaker,
}: SpeakerManagerProps) {
  const [newName, setNewName] = useState('');

  return (
    <div style={{ marginBottom: 14 }}>
      <div className="stat-label">Speakers ({speakers.length})</div>
      <div className="workflow-chips" style={{ marginBottom: 8 }}>
        {speakers.map((sp) => (
          <button
            key={sp.speaker_name}
            type="button"
            className={`btn btn-sm ${
              activeSpeakerName === sp.speaker_name ? 'btn-primary' : 'btn-secondary'
            }`}
            onClick={() => onSelectSpeaker(sp.speaker_name)}
          >
            {sp.speaker_name}
          </button>
        ))}
      </div>

      <div className="actions-row">
        <input
          className="input"
          placeholder="Add speaker (e.g. Host, Guest)"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
        />
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => {
            if (!newName.trim()) return;
            void onAddSpeaker(newName.trim());
            setNewName('');
          }}
        >
          Add
        </button>
      </div>
    </div>
  );
}
