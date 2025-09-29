import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { provideAnimations } from '@angular/platform-browser/animations';

import { FileUploadComponent } from './file-upload/file-upload.component';
import { MapViewComponent } from './map-view/map-view.component';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideRouter([]),
    provideAnimations(),
    FileUploadComponent,
    MapViewComponent
  ]
};
