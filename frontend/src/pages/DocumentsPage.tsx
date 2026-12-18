import { useState } from 'react'
import {
  CategoryCreateForm,
  CategoryManagementPanel,
  DocumentDetails,
  DocumentFilters,
  DocumentList,
  DocumentUploadForm,
} from '../components/documents'
import { useDocumentsPage } from '../hooks/useDocumentsPage'

type DocumentsPageProps = {
  canManageDocuments: boolean
}

export function DocumentsPage({
  canManageDocuments,
}: DocumentsPageProps) {
  const documents = useDocumentsPage()
  const [isCategoryManagementOpen, setIsCategoryManagementOpen] =
    useState(false)

  return (
    <section className="documents-page" aria-labelledby="documents-title">
      <header className="admin-page-heading">
        <div>
          <p className="eyebrow">KNOWLEDGE BASE</p>
          <h1 id="documents-title">Documenti</h1>
          <p>Cerca e consulta i documenti disponibili e il loro stato.</p>
        </div>
        <div className="documents-heading-actions">
          {documents.processingDocumentId && (
            <span className="documents-inline-status" role="status">
              Indicizzazione in corso...
            </span>
          )}
          <span className="admin-count">{documents.page.total} documenti</span>
          {canManageDocuments && (
            <>
              <button
                className="secondary-button"
                type="button"
                onClick={() => setIsCategoryManagementOpen((isOpen) => !isOpen)}
              >
                {isCategoryManagementOpen
                  ? 'Chiudi gestione'
                  : 'Gestisci categorie'}
              </button>
              <button
                className="secondary-button"
                type="button"
                disabled={documents.isCreatingCategory}
                onClick={() => {
                  if (documents.isCategoryFormOpen) {
                    documents.setIsCategoryFormOpen(false)
                  } else {
                    documents.openCategoryForm()
                  }
                }}
              >
                {documents.isCategoryFormOpen
                  ? 'Annulla categoria'
                  : 'Nuova categoria'}
              </button>
              <button
                className="primary-button"
                type="button"
                disabled={
                  documents.isUploading ||
                  Boolean(documents.processingDocumentId)
                }
                onClick={() => {
                  documents.setUploadError(null)
                  documents.setIsUploadFormOpen((isOpen) => !isOpen)
                }}
              >
                {documents.isUploading
                  ? 'Caricamento...'
                  : documents.processingDocumentId
                    ? 'Indicizzazione...'
                    : documents.isUploadFormOpen
                      ? 'Chiudi caricamento'
                      : 'Carica documento'}
              </button>
            </>
          )}
        </div>
      </header>

      {!canManageDocuments && (
        <p className="admin-hint documents-permission-note">
          Questo è l’archivio condiviso; il caricamento è riservato ai ruoli
          Gestore contenuti e Amministratore. Per usare file privati in una
          conversazione, torna alla chat e seleziona “Allega file”.
        </p>
      )}

      {documents.isCategoryFormOpen && canManageDocuments && (
        <CategoryCreateForm
          isCreating={documents.isCreatingCategory}
          error={documents.categoryActionError}
          onCancel={() => documents.setIsCategoryFormOpen(false)}
          onSubmit={documents.handleCreateCategory}
        />
      )}
      {isCategoryManagementOpen && canManageDocuments && (
        <CategoryManagementPanel
          categories={documents.categories}
          isLoading={documents.isLoadingCategories}
          error={documents.categoryActionError}
          onUpdate={documents.handleUpdateCategory}
          onDelete={documents.handleDeleteCategory}
        />
      )}
      {documents.categoryActionNotice && (
        <p className="admin-feedback success" role="status">
          {documents.categoryActionNotice}
        </p>
      )}

      {documents.isUploadFormOpen && canManageDocuments && (
        <DocumentUploadForm
          categories={documents.categories}
          isLoadingCategories={documents.isLoadingCategories}
          isUploading={documents.isUploading}
          error={documents.uploadError}
          onCancel={() => documents.setIsUploadFormOpen(false)}
          onSubmit={documents.handleUpload}
        />
      )}
      {documents.uploadNotice && (
        <p className="admin-feedback success" role="status">
          {documents.uploadNotice}
        </p>
      )}
      {documents.uploadError && !documents.isUploadFormOpen && (
        <p className="admin-feedback error" role="alert">
          {documents.uploadError}
        </p>
      )}
      {documents.documentActionError && (
        <p className="admin-feedback error" role="alert">
          {documents.documentActionError}
        </p>
      )}
      {documents.documentActionNotice && (
        <p className="admin-feedback success" role="status">
          {documents.documentActionNotice}
        </p>
      )}

      <DocumentFilters
        categories={documents.categories}
        filters={documents.filters}
        onChange={documents.setFilters}
        onApply={documents.applyFilters}
        onReset={documents.resetFilters}
      />

      {documents.categoryError && (
        <p className="admin-feedback error" role="alert">
          Impossibile caricare le categorie: {documents.categoryError}
        </p>
      )}
      {documents.error && (
        <p className="admin-feedback error" role="alert">
          {documents.error}
        </p>
      )}

      <div className="documents-layout">
        <DocumentList
          page={documents.page}
          isLoading={documents.isLoading}
          isLoadingCategories={documents.isLoadingCategories}
          error={documents.error}
          selectedDocumentId={documents.selectedDocumentId}
          onSelect={documents.selectDocument}
          onPageChange={documents.changePage}
        />
        <DocumentDetails
          document={documents.selectedDocument}
          categories={documents.categories}
          canManageDocuments={canManageDocuments}
          actionInProgress={documents.documentAction}
          hasPendingIndexing={Boolean(documents.processingDocumentId)}
          isLoading={documents.isLoadingDetail}
          error={documents.detailError}
          onDownload={(document) =>
            void documents.handleDownloadDocument(document)
          }
          onUpdate={documents.handleUpdateDocument}
          onReplace={documents.handleReplaceDocumentFile}
          onDelete={(document) =>
            void documents.handleDeleteDocument(document)
          }
        />
      </div>
    </section>
  )
}
