package tr.tayers.application.service;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tr.tayers.application.dto.DataDatesDto;
import tr.tayers.domain.repository.DataDatesRepository;

@Service
@Transactional(readOnly = true)
public class DataDatesService {

    private final DataDatesRepository dataDatesRepository;

    public DataDatesService(DataDatesRepository dataDatesRepository) {
        this.dataDatesRepository = dataDatesRepository;
    }

    public DataDatesDto getDates() {
        return DataDatesDto.from(dataDatesRepository.find());
    }
}
