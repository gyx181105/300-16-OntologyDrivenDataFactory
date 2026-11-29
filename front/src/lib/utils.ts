
import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

/**
 * Merge conditional class names and resolve
 * conflicting Tailwind CSS utility classes.
 *
 * @example
 * cn("px-2 py-1", "px-4")
 * // "py-1 px-4"
 *
 * @example
 * cn("text-sm", isActive && "font-medium")
 */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs))
}
