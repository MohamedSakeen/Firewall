import { useEffect, useRef, useState } from 'react';

export default function ConfirmButton({
  label,
  confirmLabel = 'Confirm?',
  onConfirm,
  disabled = false,
  className = '',
  style,
  confirmStyle,
  title,
  children,
}) {
  const [armed, setArmed] = useState(false);
  const timerRef = useRef(null);

  useEffect(() => () => clearTimeout(timerRef.current), []);

  const handleClick = (e) => {
    e.stopPropagation();
    if (disabled) return;
    if (!armed) {
      setArmed(true);
      clearTimeout(timerRef.current);
      timerRef.current = setTimeout(() => setArmed(false), 3000);
      return;
    }
    clearTimeout(timerRef.current);
    setArmed(false);
    onConfirm?.();
  };

  const activeStyle = armed
    ? (confirmStyle || { background: 'var(--danger)', color: '#fff', border: '1px solid var(--danger)' })
    : style;

  return (
    <button
      type="button"
      onClick={handleClick}
      disabled={disabled}
      title={armed ? 'Click again to confirm' : title}
      className={`transition-colors disabled:opacity-50 ${className}`}
      style={activeStyle}
    >
      {armed ? confirmLabel : (children || label)}
    </button>
  );
}
