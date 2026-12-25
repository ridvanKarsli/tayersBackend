package tr.tayers.application.exception;

/** Mesaj kullanıcıya gösterilir. */
public class ResourceNotFoundException extends RuntimeException {

    private static final long serialVersionUID = 1L;

    public ResourceNotFoundException(String message) {
        super(message);
    }
}
