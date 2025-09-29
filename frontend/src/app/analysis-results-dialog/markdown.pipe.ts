import { Pipe, PipeTransform } from '@angular/core';
import { marked } from 'marked';

@Pipe({
  name: 'markdown',
  standalone: true
})
export class MarkdownPipe implements PipeTransform {
  transform(value: string | null | undefined): string | null {
    if (!value) return null;
    
    try {
      return marked.parse(value) as unknown as string; 
    } catch (error) {
      console.error('Markdown parsing error:', error);
      return value;
    }
  }
}