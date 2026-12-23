import { useEffect, useRef } from 'react';
import { connectSocket } from '../services/socket';

export default function useSocketEvent(eventMap) {
  const handlersRef = useRef(eventMap);
  useEffect(() => {
    handlersRef.current = eventMap;
  }, [eventMap]);

  const eventKey = Object.keys(eventMap || {}).sort().join('|');

  useEffect(() => {
    if (!eventKey) return undefined;
    const socket = connectSocket();
    const names = eventKey.split('|');
    const listeners = names.map((name) => {
      const fn = (payload) => {
        handlersRef.current?.[name]?.(payload);
      };
      socket.on(name, fn);
      return [name, fn];
    });
    return () => {
      listeners.forEach(([name, fn]) => socket.off(name, fn));
    };
  }, [eventKey]);
}
