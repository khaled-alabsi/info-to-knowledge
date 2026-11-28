import { useEffect, useRef, useState } from "react";
import CopyButton from "./CopyButton";
import Icon from "./Icon";
import { usePersistentState } from "../viewState";

// A screen this narrow or narrower is a phone's: the page's own narrow layout begins below 768 px
const SMALL_SCREEN = "(max-width: 767px)";

// A log that follows its end while the reader is at the end, and stays put when the reader scrolls up. Its wrap choice
// is kept in the page's cookie for every log, and starts unwrapped.
export default function LogView({ title, text, empty }: { title: string; text: string; empty: string }) {
  const box = useRef<HTMLPreElement>(null);
  const [isFollowing, setIsFollowing] = useState(true);
  const [isWrapped, setIsWrapped] = usePersistentState("logWrapped", false);
  // a phone-size screen opens the log folded under its title (the owner: "i want the console to be collapsed on small
  // screen by default"); a wider one opens it
  const [isOpen, setIsOpen] = useState(() => !window.matchMedia?.(SMALL_SCREEN).matches);

  useEffect(() => {
    if (isOpen && isFollowing && box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [text, isFollowing, isOpen]);

  const onScroll = () => {
    const element = box.current;
    if (element) setIsFollowing(element.scrollHeight - element.scrollTop - element.clientHeight < 40);
  };


  return (
    <div className="card log-card">
      <div className="log-bar">
        <button type="button" className="log-title log-toggle" aria-expanded={isOpen}
          aria-label={`${isOpen ? "fold" : "open"} ${title}`} onClick={() => setIsOpen(!isOpen)}>
          <span className={`caret${isOpen ? " open" : ""}`}><Icon name="chevron" size={13} /></span>
          <Icon name="terminal" /> {title}
        </button>
        {isOpen && <div className="log-tools">
          <button className={`btn ghost small${isWrapped ? " active" : ""}`} aria-pressed={isWrapped}
            onClick={() => setIsWrapped(!isWrapped)}>
            {isWrapped && <Icon name="check" size={14} />} Wrap
          </button>
          <CopyButton getText={() => text} isDisabled={!text} />
          <button className={`btn ghost small${isFollowing ? " active" : ""}`} aria-pressed={isFollowing}
            onClick={() => setIsFollowing(true)}>
            {isFollowing && <Icon name="check" size={14} />} Follow
          </button>
        </div>}
      </div>
      {isOpen && (
        <pre className={`log${isWrapped ? " wrap" : ""}`} ref={box} onScroll={onScroll}>
          {text || <span className="log-empty">{empty}</span>}
        </pre>
      )}
    </div>
  );
}
