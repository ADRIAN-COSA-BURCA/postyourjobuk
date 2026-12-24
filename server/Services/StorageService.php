<?php
namespace App\Services;

use RuntimeException;

class StorageService {
    private AzureBlobStorage $azureStorage;
    private bool $isBlobConfigured = false;
    private string $localUploadDir;

    public function __construct() {
        // Instantiate our Azure Worker
        $this->azureStorage = new AzureBlobStorage();
        
        // Check if the worker says Azure is ready to go
        $this->isBlobConfigured = $this->azureStorage->isConfigured();
        
        // Set a fallback local directory inside the Docker container
        $this->localUploadDir = '/var/www/html/uploads/cvs/';
    }

    /**
     * Validate an uploaded CV file (extension, 5 MB cap, and finfo_file() binary MIME signature).
     * Returns ['valid' => bool, 'error' => ?string, 'mime' => ?string]
     */
    public function validateUpload(array $file): array {
        if (!isset($file['tmp_name']) || !is_string($file['tmp_name']) || !file_exists($file['tmp_name'])) {
            return ['valid' => false, 'error' => 'No valid file provided for storage.', 'mime' => null];
        }

        if (isset($file['error']) && $file['error'] !== UPLOAD_ERR_OK) {
            return ['valid' => false, 'error' => 'File upload error occurred.', 'mime' => null];
        }

        $ext = strtolower(pathinfo((string)($file['name'] ?? ''), PATHINFO_EXTENSION));
        if (!in_array($ext, ['pdf', 'docx'], true)) {
            return ['valid' => false, 'error' => 'Invalid CV format. Only PDF and DOCX files are allowed.', 'mime' => null];
        }

        $maxBytes = 5 * 1024 * 1024;
        $size = isset($file['size']) ? (int)$file['size'] : (int)filesize($file['tmp_name']);
        if ($size <= 0 || $size > $maxBytes) {
            return ['valid' => false, 'error' => 'Your CV file is too large (maximum allowed size is 5 MB).', 'mime' => null];
        }

        $detectedMime = null;
        if (function_exists('finfo_open')) {
            $finfo = finfo_open(FILEINFO_MIME_TYPE);
            $detectedMime = finfo_file($finfo, $file['tmp_name']);
            finfo_close($finfo);

            $allowedMimes = [
                'application/pdf',
                'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                'application/zip',
            ];
            if (!in_array($detectedMime, $allowedMimes, true)) {
                return ['valid' => false, 'error' => 'Invalid file format. Please upload a genuine PDF or DOCX file.', 'mime' => (string)$detectedMime];
            }
        }

        return ['valid' => true, 'error' => null, 'mime' => $detectedMime];
    }

    /**
     * Master method to store an uploaded CV file.
     */
    public function store(array $file, int $tenantId, int $jobId): string {
        $isCli = (PHP_SAPI === 'cli');
        // Validation: Did an actual file upload occur?
        if (!isset($file['tmp_name']) || (!$isCli && !is_uploaded_file($file['tmp_name'])) || ($isCli && !is_file($file['tmp_name']))) {
            throw new RuntimeException("No valid file provided for storage.");
        }

        $validation = $this->validateUpload($file);
        if (!$validation['valid']) {
            throw new RuntimeException((string)$validation['error']);
        }

        // 1. PRIMARY STRATEGY: Try Azure Blob Storage
        if ($this->isBlobConfigured) {
            try {
                // Generate unique blob name
                $uniqueName = time() . '_' . preg_replace('/[^A-Za-z0-9._-]/', '_', basename($file['name']));
                $blobName = $this->azureStorage->buildApplicantBlobName($tenantId, $jobId, $uniqueName);
                
                // Hand the temporary file to the Azure worker
                $result = $this->azureStorage->uploadFile($file['tmp_name'], $blobName, $file['type']);
                
                return $result['storage_path'];
            } catch (\Exception $e) {
                error_log("Azure Upload Failed: " . $e->getMessage() . ". Falling back to local storage.");
            }
        }

        // 2. FALLBACK STRATEGY: Local Docker File System
        return $this->storeLocal($file, $tenantId, $jobId);
    }

    /**
     * Master method to delete a CV file.
     */
    public function delete(string $path): bool {
        if (str_starts_with($path, 'blob://')) {
            if ($this->isBlobConfigured) {
                return $this->azureStorage->deleteBlob($path);
            }
            return false;
        }

        $realPath = str_replace('local://', '', $path);
        if (file_exists($realPath)) {
            return unlink($realPath);
        }
        
        return false;
    }

    /**
     * Internal helper to handle local file saves.
     */
    private function storeLocal(array $file, int $tenantId, int $jobId): string {
        $dir = $this->localUploadDir . "tenant-{$tenantId}/job-{$jobId}/";
        
        if (!is_dir($dir)) {
            if (!mkdir($dir, 0755, true) && !is_dir($dir)) {
                throw new RuntimeException("Failed to create directory: $dir");
            }
        }
        
        // ADDED: Timestamp prefix to ensure uniqueness and prevent overwriting
        $safeName = preg_replace('/[^A-Za-z0-9._-]/', '_', basename($file['name']));
        $uniqueName = time() . '_' . $safeName;
        $destination = $dir . $uniqueName;
        
        if (PHP_SAPI === 'cli' && !is_uploaded_file($file['tmp_name'])) {
            if (copy($file['tmp_name'], $destination)) {
                return "local://" . $destination;
            }
        } elseif (move_uploaded_file($file['tmp_name'], $destination)) {
            return "local://" . $destination;
        }
        
        throw new RuntimeException("Local file system upload failed. Ensure /uploads/cvs is writable.");
    }
}