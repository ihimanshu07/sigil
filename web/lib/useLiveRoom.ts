'use client';

/**
 * Watch a race reveal in step with everybody else in the room.
 *
 * The server owns the clock: this hook only reports what it is told. That is
 * deliberate — two people on different connections must see the same sector at
 * the same moment, and neither of their browsers is a trustworthy timer.
 */

import { useCallback, useEffect, useRef, useState } from 'react';

import { liveRoomUrl } from './api';

export type LiveStatus = 'idle' | 'connecting' | 'open' | 'closed' | 'error';

export interface LiveRoomState {
  status: LiveStatus;
  viewers: number;
  revealed: number;
  total: number;
  error: string | null;
  start: () => void;
}

export function useLiveRoom(roomCode: string | null, fallbackTotal: number): LiveRoomState {
  const [status, setStatus] = useState<LiveStatus>(roomCode ? 'connecting' : 'idle');
  const [viewers, setViewers] = useState(0);
  const [revealed, setRevealed] = useState(0);
  const [total, setTotal] = useState(fallbackTotal);
  const [error, setError] = useState<string | null>(null);
  const socket = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!roomCode) {
      setStatus('idle');
      return;
    }

    let closedByUs = false;
    setStatus('connecting');

    const ws = new WebSocket(liveRoomUrl(roomCode));
    socket.current = ws;

    ws.onopen = () => setStatus('open');

    ws.onmessage = (event) => {
      let message: Record<string, unknown>;
      try {
        message = JSON.parse(String(event.data));
      } catch {
        return;
      }
      switch (message.type) {
        case 'joined':
          setViewers(Number(message.viewers ?? 0));
          setRevealed(Number(message.revealed ?? 0));
          setTotal(Number(message.total ?? fallbackTotal));
          break;
        case 'sector':
        case 'finished':
          setRevealed(Number(message.revealed ?? 0));
          if (message.total) setTotal(Number(message.total));
          break;
        case 'viewers':
          setViewers(Number(message.viewers ?? 0));
          break;
        case 'error':
          setError(String(message.message ?? 'The live room failed.'));
          setStatus('error');
          break;
        default:
          break;
      }
    };

    ws.onerror = () => {
      if (!closedByUs) {
        setError('Lost the connection to the live room.');
        setStatus('error');
      }
    };

    ws.onclose = () => {
      if (!closedByUs) setStatus((current) => (current === 'error' ? current : 'closed'));
    };

    return () => {
      closedByUs = true;
      socket.current = null;
      ws.close();
    };
  }, [roomCode, fallbackTotal]);

  const start = useCallback(() => {
    const ws = socket.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: 'start' }));
    }
  }, []);

  return { status, viewers, revealed, total, error, start };
}
