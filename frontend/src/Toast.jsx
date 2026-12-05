import { useEffect, useState } from 'react';
import { AlertCircle, Check, Info, X } from 'lucide-react';

let nextToastId = 1;
const listeners = new Set();

export function pushToast(message, tone = 'info', action = null) {
    const toast = { id: nextToastId++, message, tone, action };
    listeners.forEach(listener => listener(toast));
}

export function ToastViewport() {
    const [items, setItems] = useState([]);

    useEffect(() => {
        const timers = new Map();
        function onToast(toast) {
            setItems(prev => [...prev.slice(-2), toast]);
            const timer = setTimeout(() => {
                setItems(prev => prev.filter(item => item.id !== toast.id));
                timers.delete(toast.id);
            }, toast.action ? 7000 : 2800);
            timers.set(toast.id, timer);
        }
        listeners.add(onToast);
        return () => {
            listeners.delete(onToast);
            timers.forEach(clearTimeout);
        };
    }, []);

    function dismiss(id) {
        setItems(prev => prev.filter(item => item.id !== id));
    }

    if (!items.length) return null;

    return <div className="toast-viewport" aria-live="polite" aria-label="Notifications">
        {items.map(item => {
            const Icon = item.tone === 'success' ? Check : item.tone === 'error' ? AlertCircle : Info;
            return <div key={item.id} className={`toast toast-${item.tone}`} role="status">
                <Icon size={15} className="toast-icon" aria-hidden="true" />
                <span className="toast-message">{item.message}</span>
                {item.action && <button type="button" className="toast-action" onClick={() => {
                    item.action.run();
                    dismiss(item.id);
                }}>{item.action.label}</button>}
                <button type="button" className="toast-close" aria-label="Dismiss notification" onClick={() => dismiss(item.id)}>
                    <X size={13} aria-hidden="true" />
                </button>
            </div>;
        })}
    </div>;
}
