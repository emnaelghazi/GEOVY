import { NgModule } from '@angular/core';
import { BrowserModule } from '@angular/platform-browser';
import { AppComponent } from './app.component';
import { FileUploadComponent } from './file-upload/file-upload.component';
import { MapViewComponent } from './map-view/map-view.component';
import { MatIconModule } from '@angular/material/icon';
import { HeaderComponent } from './header/header.component';
import { FooterComponent } from './footer/footer.component';
import { provideHttpClient, withInterceptorsFromDi } from '@angular/common/http';
import { LeafletModule } from '@asymmetrik/ngx-leaflet';
import { MatCardModule } from '@angular/material/card';
import { MatButtonModule } from '@angular/material/button';
import { BrowserAnimationsModule } from '@angular/platform-browser/animations';
import { MatDialogModule } from '@angular/material/dialog';
import { MatTabsModule } from '@angular/material/tabs';
import { MatExpansionModule } from '@angular/material/expansion';
import { AnalysisResultsDialogComponent } from './analysis-results-dialog/analysis-results-dialog.component';
import { MarkdownPipe } from './analysis-results-dialog/markdown.pipe';
import { SafeHtmlPipe } from './analysis-results-dialog/safe-html.pipe';
import { MarkdownModule } from 'ngx-markdown';
import {MatProgressSpinnerModule} from '@angular/material/progress-spinner';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';

@NgModule({ declarations: [
        AppComponent,
    ],
    bootstrap: [AppComponent], imports: [BrowserModule,
        LeafletModule,
        MatCardModule,
        MatIconModule,
        MatButtonModule,
        FileUploadComponent,
        HeaderComponent,
        FooterComponent,
        BrowserAnimationsModule,
        MatDialogModule,
        MatTabsModule,
        MarkdownModule,
        MatExpansionModule,
        MarkdownPipe,
        SafeHtmlPipe,
        MatDialogModule,
        AnalysisResultsDialogComponent,
        MapViewComponent,
        MatProgressSpinnerModule,
        LeafletModule,
        MatExpansionModule,
        MatSlideToggleModule
],
     providers: [provideHttpClient(withInterceptorsFromDi())] })
export class AppModule {}
