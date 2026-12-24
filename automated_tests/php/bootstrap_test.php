<?php
declare(strict_types=1);

/**
 * Isolated PHPUnit Test Bootstrap (runs inside pyj_test_web container against test-db)
 */
$projectRoot = dirname(__DIR__, 2);
require_once $projectRoot . '/vendor/autoload.php';

if (!function_exists('app_env')) {
    function app_env(string $key, string $default = ''): string {
        $val = getenv($key);
        return ($val !== false && $val !== '') ? (string)$val : $default;
    }
}

if (!defined('ROOT_PATH')) define('ROOT_PATH', $projectRoot);
if (!defined('SERVER_PATH')) define('SERVER_PATH', $projectRoot . '/server');
if (!defined('BASE_URL')) define('BASE_URL', 'http://127.0.0.1:18080');
if (!defined('DB_HOST')) define('DB_HOST', app_env('DB_HOST', 'test-db'));
if (!defined('DB_NAME')) define('DB_NAME', app_env('DB_NAME', 'postyourjobhere_test'));
if (!defined('DB_USER')) define('DB_USER', app_env('DB_USER', 'testuser'));
if (!defined('DB_PASS')) define('DB_PASS', app_env('DB_PASS', 'testpassword'));
if (!defined('DB_CHARSET')) define('DB_CHARSET', 'utf8mb4');
if (!defined('AZURE_STORAGE_ACCOUNT_NAME')) define('AZURE_STORAGE_ACCOUNT_NAME', '');
if (!defined('AZURE_STORAGE_ACCOUNT_KEY')) define('AZURE_STORAGE_ACCOUNT_KEY', '');
if (!defined('AZURE_STORAGE_CONTAINER')) define('AZURE_STORAGE_CONTAINER', 'cv-storage');
if (!defined('AZURE_STORAGE_API_VERSION')) define('AZURE_STORAGE_API_VERSION', '2023-11-03');

spl_autoload_register(function (string $class): void {
    $prefix = 'App\\';
    $baseDir = SERVER_PATH . '/';
    $len = strlen($prefix);
    if (strncmp($prefix, $class, $len) !== 0) {
        return;
    }
    $relativeClass = substr($class, $len);
    $file = $baseDir . str_replace('\\', '/', $relativeClass) . '.php';
    if (file_exists($file)) {
        require_once $file;
    }
});

if (!isset($_SESSION)) {
    $_SESSION = [];
}
