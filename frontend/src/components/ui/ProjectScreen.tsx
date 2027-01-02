import BrowserWindow from '@/components/ui/BrowserWindow';
import PhoneFrame from '@/components/ui/PhoneFrame';
import type { Project } from '@/constants/projects';

export interface ProjectScreenProps {
  project: Project;
  /** How wide the picture is shown, so a phone does not load the desktop file. */
  sizes: string;
  /** Only for a picture on the first screen. */
  preload?: boolean;
}

/** A project's screenshot in the frame of the device people use it on. */
export default function ProjectScreen(props: ProjectScreenProps) {
  const Frame = props.project.device === 'phone' ? PhoneFrame : BrowserWindow;
  return <Frame {...props} />;
}
