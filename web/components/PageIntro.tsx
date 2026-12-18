import type { ReactNode } from "react";
import Icon, { type IconName } from "./Icon";

export default function PageIntro({
  eyebrow,
  title,
  description,
  icon,
  children,
}: {
  eyebrow: string;
  title: string;
  description: string;
  icon: IconName;
  children?: ReactNode;
}) {
  return (
    <section className="portal-intro">
      <div className="page-intro">
        <span className="eyebrow">
          <Icon name={icon} size={14} />
          {eyebrow}
        </span>
        <h1>{title}</h1>
        <p>{description}</p>
        {children && <div className="portal-intro-actions">{children}</div>}
      </div>
      <div className="portal-emblem" aria-hidden="true">
        <span className="portal-emblem-orbit" />
        <span className="portal-emblem-core">
          <Icon name={icon} size={34} />
        </span>
        <i />
        <i />
        <i />
      </div>
    </section>
  );
}
