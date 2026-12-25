package tr.tayers.presentation.exception;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.dao.RecoverableDataAccessException;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.transaction.CannotCreateTransactionException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import tr.tayers.application.exception.ResourceNotFoundException;

/**
 * Hataları RFC 9457 biçiminde ve Türkçe döndürür; SQL hatası ve yığın izi yalnızca günlüğe yazılır. Spring'in
 * kendi hatalarını (400, 404, 405) {@code spring.mvc.problemdetails.enabled} aynı biçime çevirir.
 */
@RestControllerAdvice
public class GlobalExceptionHandler {

    private static final Logger LOG = LoggerFactory.getLogger(GlobalExceptionHandler.class);

    /**
     * 503 "yeniden dene" demektir: yalnızca bağlantı ve zaman aşımı hataları. Bozuk SQL ya da kısıt ihlali yazılım
     * hatasıdır, 500 olarak izlenmelidir.
     */
    @ExceptionHandler({
        CannotCreateTransactionException.class,
        TransientDataAccessException.class,
        RecoverableDataAccessException.class,
        DataAccessResourceFailureException.class
    })
    ProblemDetail handleTemporaryDataAccessFailure(Exception exception) {
        LOG.error("Geçici veritabanı erişim hatası", exception);
        return problem(HttpStatus.SERVICE_UNAVAILABLE, "Veri geçici olarak alınamıyor",
                "Veritabanına şu an ulaşılamıyor. Lütfen biraz sonra tekrar deneyin.");
    }

    @ExceptionHandler(ResourceNotFoundException.class)
    ProblemDetail handleNotFound(ResourceNotFoundException exception) {
        return problem(HttpStatus.NOT_FOUND, "Bulunamadı", exception.getMessage());
    }

    @ExceptionHandler(Exception.class)
    ProblemDetail handleUnexpected(Exception exception) {
        LOG.error("Beklenmeyen hata", exception);
        return problem(HttpStatus.INTERNAL_SERVER_ERROR, "Beklenmeyen hata",
                "İsteğiniz işlenirken beklenmeyen bir hata oluştu.");
    }

    private static ProblemDetail problem(HttpStatus status, String title, String detail) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(status, detail);
        problem.setTitle(title);
        return problem;
    }
}
