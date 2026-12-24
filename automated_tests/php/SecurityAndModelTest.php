<?php
declare(strict_types=1);

use PHPUnit\Framework\TestCase;
use App\Core\Helpers;
use App\Core\Auth;
use App\Core\Database;
use App\Core\SecurityLogger;
use App\Models\Job;
use App\Models\Applicant;
use App\Services\StorageService;

final class SecurityAndModelTest extends TestCase
{
    protected function setUp(): void
    {
        $_SESSION = [];
        $_SERVER['REMOTE_ADDR'] = '127.0.0.1';
        $_SERVER['HTTP_USER_AGENT'] = 'PHPUnit-TestAgent/1.0';
        unset($_SERVER['HTTP_X_CSRF_TOKEN']);
        $_POST = [];
    }

    /**
     * AT09: CSRF Token Lifecycle (Helpers)
     */
    public function testAT09CsrfTokenLifecycle(): void
    {
        $token1 = Helpers::csrf_token();
        $this->assertSame(64, strlen($token1), 'CSRF token should be a 64-character hex string.');
        $this->assertTrue(Helpers::csrf_verify($token1), 'Valid matching CSRF token must pass.');
        $this->assertFalse(Helpers::csrf_verify('invalid_token_value'), 'Mismatched CSRF token must fail.');
        $this->assertFalse(Helpers::csrf_verify(''), 'Empty CSRF token must fail.');

        // New session generates a distinct token
        $_SESSION = [];
        $token2 = Helpers::csrf_token();
        $this->assertNotSame($token1, $token2, 'Fresh session must generate a unique CSRF token.');
    }

    /**
     * AT10: Zero-Trust Session Fingerprinting (Auth)
     */
    public function testAT10ZeroTrustSessionFingerprinting(): void
    {
        $_SERVER['HTTP_USER_AGENT'] = 'Mozilla/5.0 TestBrowser';
        $_SERVER['REMOTE_ADDR'] = '10.0.0.42';

        $_SESSION['user_agent'] = 'Mozilla/5.0 TestBrowser';
        $_SESSION['client_ip_hash'] = hash('sha256', '10.0.0.42');

        $this->assertTrue(Auth::checkSessionFingerprint(), 'Matching UA + IP hash must pass.');

        // Simulate IP hijacking
        $_SERVER['REMOTE_ADDR'] = '192.168.1.99';
        $this->assertFalse(Auth::checkSessionFingerprint(), 'Mismatched client IP must fail fingerprint check.');

        // Restore IP, simulate User-Agent spoofing
        $_SERVER['REMOTE_ADDR'] = '10.0.0.42';
        $_SERVER['HTTP_USER_AGENT'] = 'EvilBot/9.9';
        $this->assertFalse(Auth::checkSessionFingerprint(), 'Mismatched User-Agent must fail fingerprint check.');
    }

    /**
     * AT11: Binary Payload Validation (StorageService)
     */
    public function testAT11BinaryPayloadValidation(): void
    {
        $storage = new StorageService();

        // 1. PHP webshell renamed as .pdf
        $fakePdf = sys_get_temp_dir() . '/test_fake_shell.pdf';
        file_put_contents($fakePdf, "<?php system(\$_GET['cmd']); ?>");
        $fakeFile = [
            'name'     => 'malicious_cv.pdf',
            'tmp_name' => $fakePdf,
            'type'     => 'application/pdf',
            'size'     => filesize($fakePdf),
            'error'    => UPLOAD_ERR_OK,
        ];

        // 2. Oversized > 5 MB file
        $bigPdf = sys_get_temp_dir() . '/test_oversized.pdf';
        file_put_contents($bigPdf, "%PDF-1.4\n" . str_repeat("A", 5 * 1024 * 1024 + 1024));
        $bigFile = [
            'name'     => 'oversized_cv.pdf',
            'tmp_name' => $bigPdf,
            'type'     => 'application/pdf',
            'size'     => filesize($bigPdf),
            'error'    => UPLOAD_ERR_OK,
        ];

        // 3. Genuine PDF header
        $realPdf = sys_get_temp_dir() . '/test_valid.pdf';
        file_put_contents($realPdf, "%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n");
        $realFile = [
            'name'     => 'valid_cv.pdf',
            'tmp_name' => $realPdf,
            'type'     => 'application/pdf',
            'size'     => filesize($realPdf),
            'error'    => UPLOAD_ERR_OK,
        ];

        try {
            $this->assertTrue(
                method_exists($storage, 'validateUpload'),
                'StorageService must expose validateUpload() to enforce MIME & 5MB cap at the service layer.'
            );
            $this->assertFalse($storage->validateUpload($fakeFile)['valid'], 'PHP file masquerading as .pdf must be rejected.');
            $this->assertFalse($storage->validateUpload($bigFile)['valid'], 'File exceeding 5MB cap must be rejected.');
            $this->assertTrue($storage->validateUpload($realFile)['valid'], 'Genuine PDF under 5MB must pass.');
        } finally {
            @unlink($fakePdf);
            @unlink($bigPdf);
            @unlink($realPdf);
        }
    }

    /**
     * AT12: Tenant-Scoped Job CRUD (Job)
     */
    public function testAT12TenantScopedJobCrud(): void
    {
        $jobModel = new Job();

        // Tenant 1 creates a job
        $newJobId = (int)$jobModel->createJob([
            'tenant_id'       => 1,
            'title'           => 'Automated Test DevOps Engineer',
            'description'     => 'Manage isolated Docker test infrastructure and CI/CD pipelines across cloud environments.',
            'requirements'    => 'Docker, Linux, PHP 8.2, MySQL',
            'location'        => 'Remote',
            'salary'          => '65000',
            'employment_type' => 'full-time',
            'status'          => 'active',
        ]);
        $this->assertGreaterThan(0, $newJobId);
        $this->assertTrue($jobModel->belongsToTenant($newJobId, 1));
        $this->assertFalse($jobModel->belongsToTenant($newJobId, 2));

        // Tenant 1 updates its own job
        $this->assertTrue($jobModel->updateJobSecure(1, $newJobId, ['salary' => '68000']));
        $updated = $jobModel->find($newJobId);
        $this->assertSame('68000', $updated['salary']);

        // Cross-tenant isolation: Tenant 1 cannot edit or delete Tenant 2's job (201)
        $this->assertFalse($jobModel->belongsToTenant(201, 1));
        $this->assertFalse($jobModel->updateJobSecure(1, 201, ['title' => 'Hacked Title']));
        $this->assertFalse($jobModel->deleteJobSecure(1, 201));

        // Cleanup: Tenant 1 deletes its own test job
        $this->assertTrue($jobModel->deleteJobSecure(1, $newJobId));
    }

    /**
     * AT13: Scoped Job Search (Job::search)
     */
    public function testAT13ScopedJobSearch(): void
    {
        $jobModel = new Job();

        // "manager" should match Job 101 (Title: Senior Site Project Manager)
        // and MUST NOT match Job 102 (Data Analyst — mentions "managers" only in description)
        $results = $jobModel->search('manager');
        $jobIds = array_map(fn($r) => (int)$r['job_id'], $results);

        $this->assertContains(101, $jobIds, 'Scoped search must match Job 101 by title.');
        $this->assertNotContains(102, $jobIds, 'Scoped search must NOT false-match description noise in Job 102.');

        // Also verify company, location, and industry matching
        $byIndustry = array_map(fn($r) => (int)$r['job_id'], $jobModel->search('Healthcare'));
        $this->assertContains(201, $byIndustry, 'Scoped search must match by tenant industry.');
    }

    /**
     * AT14: BOLA Status Mutation (Applicant::updateStatusSecure)
     */
    public function testAT14BolaStatusMutation(): void
    {
        $appModel = new Applicant();

        // Valid transition for Tenant 1's Applicant 1001
        $updated = $appModel->updateStatusSecure(1, 1001, 'interviewing');
        $this->assertNotNull($updated);
        $this->assertSame('interviewing', $updated['status']);

        // Cross-tenant BOLA attempt: Tenant 1 trying to mutate Tenant 2's Applicant 2001
        $blocked = $appModel->updateStatusSecure(1, 2001, 'rejected');
        $this->assertNull($blocked, 'Cross-tenant status mutation must be blocked.');

        $tenant2Cand = $appModel->find(2001);
        $this->assertSame('reviewed', $tenant2Cand['status'], 'Tenant 2 candidate status must remain unchanged.');

        // Restore Applicant 1001
        $appModel->updateStatusSecure(1, 1001, 'reviewed');
    }

    /**
     * AT15: Candidate Ranking (Applicant::getJobApplicants DESC)
     */
    public function testAT15CandidateRanking(): void
    {
        $appModel = new Applicant();
        $ranked = $appModel->getJobApplicants(1, 101, 'ai_score', 'DESC');
        $scores = array_map(fn($a) => (int)$a['ai_score'], $ranked);

        $this->assertSame([94, 78, 62], $scores, 'Applicants must be ranked strictly by ai_score DESC.');
    }

    /**
     * AT16: Tenant Suspension (Admin / Auth::isTenantActive)
     */
    public function testAT16TenantSuspension(): void
    {
        $db = Database::getInstance();

        // Suspend Tenant 2
        $db->query("UPDATE tenants SET status = 'suspended', is_active = 0 WHERE tenant_id = 2");
        $_SESSION['tenant_id'] = 2;
        $this->assertFalse(Auth::isTenantActive(), 'Suspended tenant must fail Auth::isTenantActive().');

        // Restore Tenant 2
        $db->query("UPDATE tenants SET status = 'active', is_active = 1 WHERE tenant_id = 2");
        $this->assertTrue(Auth::isTenantActive(), 'Re-activated tenant must pass Auth::isTenantActive().');
    }

    /**
     * AT17: Forensic Logging (SecurityLogger -> system_logs)
     */
    public function testAT17ForensicLogging(): void
    {
        $marker = 'AT17_FORENSIC_BOLA_MARKER_' . time();
        SecurityLogger::logAlert('AT17_BOLA_TEST', 1, $marker, 'CRITICAL');

        $db = Database::getInstance();
        $row = $db->fetchOne(
            "SELECT * FROM system_logs WHERE action_type = 'AT17_BOLA_TEST' ORDER BY log_id DESC LIMIT 1"
        );

        $this->assertIsArray($row);
        $this->assertSame('CRITICAL', $row['severity']);
        $this->assertSame(1, (int)$row['tenant_id']);
        $decoded = json_decode((string)$row['details'], true);
        $this->assertIsArray($decoded);
        $this->assertSame($marker, $decoded['message']);
    }

    /**
     * AT18: Storage Failover (StorageService local fallback when Azure unconfigured)
     */
    public function testAT18StorageFailover(): void
    {
        $storage = new StorageService();
        $tmpPdf = sys_get_temp_dir() . '/at18_failover_cv.pdf';
        file_put_contents($tmpPdf, "%PDF-1.4\n%AT18 local failover test\n%%EOF\n");

        $file = [
            'name'     => 'candidate_failover.pdf',
            'tmp_name' => $tmpPdf,
            'type'     => 'application/pdf',
            'size'     => filesize($tmpPdf),
            'error'    => UPLOAD_ERR_OK,
        ];

        $storedPath = $storage->store($file, 1, 101);
        $this->assertStringStartsWith('local://', $storedPath, 'Unconfigured Azure must fail over to local:// storage.');
        $realPath = str_replace('local://', '', $storedPath);
        $this->assertFileExists($realPath, 'Failover CV file must exist on local disk.');

        // Verify cleanup
        $this->assertTrue($storage->delete($storedPath));
        $this->assertFileDoesNotExist($realPath);
    }
}
