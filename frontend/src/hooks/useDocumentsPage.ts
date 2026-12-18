import { useEffect, useState, type FormEvent } from 'react'
import {
  createDocumentCategory as createDocumentCategoryRequest,
  deleteDocumentCategory as deleteDocumentCategoryRequest,
  deleteDocument as deleteDocumentRequest,
  downloadDocument as downloadDocumentRequest,
  getDocument,
  listDocumentCategories,
  listDocuments,
  replaceDocumentFile as replaceDocumentFileRequest,
  updateDocument as updateDocumentRequest,
  updateDocumentCategory as updateDocumentCategoryRequest,
  uploadDocument as uploadDocumentRequest,
} from '../services/documentsApi'
import type {
  DocumentCategory,
  DocumentCategoryCreatePayload,
  DocumentCategoryUpdatePayload,
  DocumentFilters,
  DocumentListResponse,
  DocumentUpdatePayload,
  KnowledgeDocument,
} from '../types/document'
import {
  DOCUMENT_PAGE_SIZE,
  INITIAL_DOCUMENT_FILTERS,
} from '../utils/documents'
import { getErrorMessage } from '../utils/errors'

type DocumentAction =
  | 'saving'
  | 'replacing'
  | 'deleting'
  | 'downloading'
  | null

export function useDocumentsPage() {
  const [categories, setCategories] = useState<DocumentCategory[]>([])
  const [isCategoryFormOpen, setIsCategoryFormOpen] = useState(false)
  const [isCreatingCategory, setIsCreatingCategory] = useState(false)
  const [categoryActionError, setCategoryActionError] = useState<string | null>(
    null,
  )
  const [categoryActionNotice, setCategoryActionNotice] = useState<
    string | null
  >(null)
  const [filters, setFilters] =
    useState<DocumentFilters>(INITIAL_DOCUMENT_FILTERS)
  const [appliedFilters, setAppliedFilters] =
    useState<DocumentFilters>(INITIAL_DOCUMENT_FILTERS)
  const [page, setPage] = useState<DocumentListResponse>({
    items: [],
    total: 0,
    offset: 0,
    limit: DOCUMENT_PAGE_SIZE,
  })
  const [listRefreshKey, setListRefreshKey] = useState(0)
  const [selectedDocumentId, setSelectedDocumentId] = useState<string | null>(
    null,
  )
  const [selectedDocument, setSelectedDocument] =
    useState<KnowledgeDocument | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isLoadingCategories, setIsLoadingCategories] = useState(true)
  const [isLoadingDetail, setIsLoadingDetail] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [categoryError, setCategoryError] = useState<string | null>(null)
  const [detailError, setDetailError] = useState<string | null>(null)
  const [isUploadFormOpen, setIsUploadFormOpen] = useState(false)
  const [isUploading, setIsUploading] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [uploadNotice, setUploadNotice] = useState<string | null>(null)
  const [documentActionError, setDocumentActionError] = useState<string | null>(
    null,
  )
  const [documentActionNotice, setDocumentActionNotice] = useState<
    string | null
  >(null)
  const [documentAction, setDocumentAction] = useState<DocumentAction>(null)
  const [processingDocumentId, setProcessingDocumentId] = useState<
    string | null
  >(null)

  useEffect(() => {
    let isCurrent = true
    listDocumentCategories()
      .then((result) => {
        if (isCurrent) setCategories(result)
      })
      .catch((requestError: unknown) => {
        if (isCurrent) setCategoryError(getErrorMessage(requestError))
      })
      .finally(() => {
        if (isCurrent) setIsLoadingCategories(false)
      })
    return () => {
      isCurrent = false
    }
  }, [])

  useEffect(() => {
    let isCurrent = true
    listDocuments(appliedFilters, page.offset, DOCUMENT_PAGE_SIZE)
      .then((result) => {
        if (isCurrent) {
          setPage(result)
          const pendingDocument = result.items.find(
            (document) =>
              document.processing_status === 'uploaded' ||
              document.processing_status === 'processing',
          )
          if (pendingDocument) {
            setProcessingDocumentId((current) => current ?? pendingDocument.id)
          }
        }
      })
      .catch((requestError: unknown) => {
        if (isCurrent) setError(getErrorMessage(requestError))
      })
      .finally(() => {
        if (isCurrent) setIsLoading(false)
      })
    return () => {
      isCurrent = false
    }
  }, [appliedFilters, page.offset, listRefreshKey])

  useEffect(() => {
    if (!selectedDocumentId) return

    let isCurrent = true
    getDocument(selectedDocumentId)
      .then((result) => {
        if (isCurrent) setSelectedDocument(result)
      })
      .catch((requestError: unknown) => {
        if (isCurrent) {
          setSelectedDocument(null)
          setDetailError(getErrorMessage(requestError))
        }
      })
      .finally(() => {
        if (isCurrent) setIsLoadingDetail(false)
      })
    return () => {
      isCurrent = false
    }
  }, [selectedDocumentId])

  useEffect(() => {
    if (!processingDocumentId) return

    const documentId = processingDocumentId
    let isCurrent = true
    let timer: number | undefined
    async function refreshProcessingStatus() {
      try {
        const document = await getDocument(documentId)
        if (!isCurrent) return

        setPage((current) => ({
          ...current,
          items: current.items.map((item) =>
            item.id === document.id ? document : item,
          ),
        }))
        setUploadError(null)
        if (selectedDocumentId === document.id) {
          setSelectedDocument(document)
        }

        if (
          document.processing_status === 'ready' ||
          document.processing_status === 'error'
        ) {
          setProcessingDocumentId(null)
          setListRefreshKey((current) => current + 1)
          setUploadNotice(
            document.processing_status === 'ready'
              ? `Indicizzazione completata per "${document.title}".`
              : `Indicizzazione non riuscita per "${document.title}". Controlla il dettaglio del documento.`,
          )
          return
        }

        timer = window.setTimeout(() => {
          void refreshProcessingStatus()
        }, 2000)
      } catch (requestError) {
        if (!isCurrent) return
        setUploadError(
          `Impossibile aggiornare lo stato: ${getErrorMessage(requestError)}`,
        )
        timer = window.setTimeout(() => {
          void refreshProcessingStatus()
        }, 5000)
      }
    }

    void refreshProcessingStatus()
    return () => {
      isCurrent = false
      if (timer !== undefined) window.clearTimeout(timer)
    }
  }, [processingDocumentId, selectedDocumentId])

  async function handleUpload(formData: FormData) {
    setIsUploading(true)
    setUploadError(null)
    setUploadNotice(null)
    try {
      const document = await uploadDocumentRequest(formData)
      setIsUploadFormOpen(false)
      setFilters(INITIAL_DOCUMENT_FILTERS)
      setAppliedFilters({ ...INITIAL_DOCUMENT_FILTERS })
      setPage((current) => ({ ...current, offset: 0 }))
      setIsLoading(true)
      setError(null)
      setSelectedDocumentId(document.id)
      setSelectedDocument(document)
      setIsLoadingDetail(false)
      setListRefreshKey((current) => current + 1)
      if (
        document.processing_status === 'uploaded' ||
        document.processing_status === 'processing'
      ) {
        setProcessingDocumentId(document.id)
        setUploadNotice(
          `Documento "${document.title}" caricato. Indicizzazione in corso.`,
        )
      } else {
        setUploadNotice(
          document.processing_status === 'ready'
            ? `Documento "${document.title}" disponibile.`
            : `Indicizzazione non riuscita per "${document.title}". Controlla il dettaglio del documento.`,
        )
      }
    } catch (requestError) {
      setUploadError(getErrorMessage(requestError))
    } finally {
      setIsUploading(false)
    }
  }

  function openCategoryForm() {
    setCategoryActionError(null)
    setCategoryActionNotice(null)
    setIsCategoryFormOpen(true)
  }

  async function handleCreateCategory(
    data: DocumentCategoryCreatePayload,
  ): Promise<boolean> {
    setIsCreatingCategory(true)
    setCategoryActionError(null)
    setCategoryActionNotice(null)
    try {
      const category = await createDocumentCategoryRequest(data)
      setCategories((current) =>
        [...current.filter((item) => item.id !== category.id), category].sort(
          (left, right) => left.name.localeCompare(right.name),
        ),
      )
      setCategoryError(null)
      setCategoryActionNotice(`Categoria "${category.name}" creata.`)
      setIsCategoryFormOpen(false)
      return true
    } catch (requestError) {
      setCategoryActionError(getErrorMessage(requestError))
      return false
    } finally {
      setIsCreatingCategory(false)
    }
  }

  async function handleUpdateCategory(
    categoryId: string,
    data: DocumentCategoryUpdatePayload,
  ): Promise<boolean> {
    setCategoryActionError(null)
    setCategoryActionNotice(null)
    try {
      const updated = await updateDocumentCategoryRequest(categoryId, data)
      setCategories((current) =>
        current
          .map((category) => (category.id === updated.id ? updated : category))
          .sort((left, right) => left.name.localeCompare(right.name)),
      )
      const updateDocumentCategories = (document: KnowledgeDocument) => ({
        ...document,
        categories: document.categories.map((category) =>
          category.id === updated.id ? updated : category,
        ),
      })
      setPage((current) => ({
        ...current,
        items: current.items.map(updateDocumentCategories),
      }))
      setSelectedDocument((current) =>
        current ? updateDocumentCategories(current) : current,
      )
      setCategoryError(null)
      setCategoryActionNotice(`Categoria "${updated.name}" aggiornata.`)
      setIsLoading(true)
      setListRefreshKey((current) => current + 1)
      return true
    } catch (requestError) {
      setCategoryActionError(getErrorMessage(requestError))
      return false
    }
  }

  async function handleDeleteCategory(categoryId: string): Promise<boolean> {
    const category = categories.find((item) => item.id === categoryId)
    if (!category) {
      setCategoryActionError('La categoria selezionata non è più disponibile.')
      return false
    }
    setCategoryActionError(null)
    setCategoryActionNotice(null)
    try {
      await deleteDocumentCategoryRequest(categoryId)
      setCategories((current) =>
        current.filter((item) => item.id !== categoryId),
      )
      setFilters((current) =>
        current.categoryId === categoryId
          ? { ...current, categoryId: '' }
          : current,
      )
      setAppliedFilters((current) =>
        current.categoryId === categoryId
          ? { ...current, categoryId: '' }
          : current,
      )
      if (appliedFilters.categoryId === categoryId) {
        setPage((current) => ({ ...current, offset: 0 }))
      }
      setCategoryError(null)
      setCategoryActionNotice(
        `Categoria "${category.name}" eliminata. I documenti sono stati mantenuti.`,
      )
      setIsLoading(true)
      setListRefreshKey((current) => current + 1)
      if (selectedDocumentId) {
        setIsLoadingDetail(true)
        try {
          const refreshed = await getDocument(selectedDocumentId)
          setSelectedDocument(refreshed)
          setDetailError(null)
        } catch (requestError) {
          setSelectedDocument(null)
          setDetailError(getErrorMessage(requestError))
        } finally {
          setIsLoadingDetail(false)
        }
      }
      return true
    } catch (requestError) {
      setCategoryActionError(getErrorMessage(requestError))
      return false
    }
  }

  async function handleUpdateDocument(
    document: KnowledgeDocument,
    data: DocumentUpdatePayload,
  ): Promise<boolean> {
    setDocumentAction('saving')
    setDocumentActionError(null)
    setDocumentActionNotice(null)
    try {
      const updated = await updateDocumentRequest(document.id, data)
      setSelectedDocument((current) =>
        current?.id === updated.id ? updated : current,
      )
      setPage((current) => ({
        ...current,
        items: current.items.map((item) =>
          item.id === updated.id ? updated : item,
        ),
      }))
      setIsLoading(true)
      setListRefreshKey((current) => current + 1)
      setDocumentActionNotice('Metadati aggiornati.')
      return true
    } catch (requestError) {
      setDocumentActionError(getErrorMessage(requestError))
      return false
    } finally {
      setDocumentAction(null)
    }
  }

  async function handleReplaceDocumentFile(
    document: KnowledgeDocument,
    file: File,
  ): Promise<boolean> {
    setDocumentAction('replacing')
    setUploadNotice(null)
    setDocumentActionError(null)
    setDocumentActionNotice(null)
    try {
      const updated = await replaceDocumentFileRequest(document.id, file)
      setSelectedDocument((current) =>
        current?.id === updated.id ? updated : current,
      )
      setPage((current) => ({
        ...current,
        items: current.items.map((item) =>
          item.id === updated.id ? updated : item,
        ),
      }))
      setIsLoading(true)
      setListRefreshKey((current) => current + 1)
      if (
        updated.processing_status === 'uploaded' ||
        updated.processing_status === 'processing'
      ) {
        setProcessingDocumentId(updated.id)
        setDocumentActionNotice(
          `File sostituito. Indicizzazione in corso per "${updated.title}".`,
        )
      } else {
        setDocumentActionNotice(
          updated.processing_status === 'ready'
            ? `File sostituito. "${updated.title}" è disponibile.`
            : `File sostituito, ma l’indicizzazione di "${updated.title}" non è riuscita.`,
        )
      }
      return true
    } catch (requestError) {
      setDocumentActionError(getErrorMessage(requestError))
      return false
    } finally {
      setDocumentAction(null)
    }
  }

  async function handleDeleteDocument(document: KnowledgeDocument) {
    setDocumentAction('deleting')
    setUploadNotice(null)
    setDocumentActionError(null)
    setDocumentActionNotice(null)
    try {
      await deleteDocumentRequest(document.id)
      setSelectedDocumentId((current) =>
        current === document.id ? null : current,
      )
      setSelectedDocument((current) =>
        current?.id === document.id ? null : current,
      )
      setIsLoading(true)
      setPage((current) => ({
        ...current,
        offset:
          current.items.length === 1 && current.offset > 0
            ? Math.max(0, current.offset - DOCUMENT_PAGE_SIZE)
            : current.offset,
      }))
      setListRefreshKey((current) => current + 1)
      setDocumentActionNotice(`Documento "${document.title}" eliminato.`)
    } catch (requestError) {
      setDocumentActionError(getErrorMessage(requestError))
    } finally {
      setDocumentAction(null)
    }
  }

  async function handleDownloadDocument(document: KnowledgeDocument) {
    setDocumentAction('downloading')
    setDocumentActionError(null)
    setDocumentActionNotice(null)
    try {
      const file = await downloadDocumentRequest(document.id)
      const objectUrl = URL.createObjectURL(file)
      const link = window.document.createElement('a')
      link.href = objectUrl
      link.download = document.original_name ?? document.title
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
      setDocumentActionNotice('Download avviato.')
    } catch (requestError) {
      setDocumentActionError(getErrorMessage(requestError))
    } finally {
      setDocumentAction(null)
    }
  }

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsLoading(true)
    setError(null)
    setSelectedDocumentId(null)
    setSelectedDocument(null)
    setDetailError(null)
    setUploadNotice(null)
    setDocumentActionError(null)
    setDocumentActionNotice(null)
    setIsLoadingDetail(false)
    setPage((current) => ({ ...current, offset: 0 }))
    setAppliedFilters({
      ...filters,
      search: filters.search.trim(),
    })
  }

  function resetFilters() {
    setFilters(INITIAL_DOCUMENT_FILTERS)
    setAppliedFilters({ ...INITIAL_DOCUMENT_FILTERS })
    setIsLoading(true)
    setError(null)
    setSelectedDocumentId(null)
    setSelectedDocument(null)
    setDetailError(null)
    setUploadNotice(null)
    setDocumentActionError(null)
    setDocumentActionNotice(null)
    setIsLoadingDetail(false)
    setPage((current) => ({ ...current, offset: 0 }))
  }

  function selectDocument(documentId: string) {
    if (selectedDocumentId === documentId && !detailError) return
    setSelectedDocumentId(documentId)
    setSelectedDocument(null)
    setDetailError(null)
    setUploadNotice(null)
    setDocumentActionError(null)
    setDocumentActionNotice(null)
    setIsLoadingDetail(true)
  }

  function changePage(offset: number) {
    setIsLoading(true)
    setError(null)
    setPage((current) => ({ ...current, offset }))
  }

  return {
    categories,
    isCategoryFormOpen,
    setIsCategoryFormOpen,
    isCreatingCategory,
    categoryActionError,
    categoryActionNotice,
    openCategoryForm,
    handleCreateCategory,
    handleUpdateCategory,
    handleDeleteCategory,
    filters,
    setFilters,
    page,
    selectedDocumentId,
    selectedDocument,
    isLoading,
    isLoadingCategories,
    isLoadingDetail,
    error,
    categoryError,
    detailError,
    isUploadFormOpen,
    setIsUploadFormOpen,
    isUploading,
    uploadError,
    setUploadError,
    uploadNotice,
    documentActionError,
    documentActionNotice,
    documentAction,
    processingDocumentId,
    handleUpload,
    handleUpdateDocument,
    handleReplaceDocumentFile,
    handleDeleteDocument,
    handleDownloadDocument,
    applyFilters,
    resetFilters,
    selectDocument,
    changePage,
  }
}
